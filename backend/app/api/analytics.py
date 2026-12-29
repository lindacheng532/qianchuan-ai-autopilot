from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdvertiserAccount, AdPlan, MetricSnapshot

router = APIRouter(prefix="/analytics", tags=["analytics"])

DEFAULT_FRESHNESS_MINUTES = 30


def _roi(revenue: Decimal, spend: Decimal) -> Decimal | None:
    if spend <= 0:
        return None
    return (revenue / spend).quantize(Decimal("0.0001"))


def _ratio(numerator: int | Decimal, denominator: int | Decimal, places: str = "0.0001") -> Decimal | None:
    if denominator <= 0:
        return None
    return (Decimal(numerator) / Decimal(denominator)).quantize(Decimal(places))


def _ad_metrics(spend: Decimal, revenue: Decimal, impressions: int, clicks: int, orders: int) -> dict:
    return {
        "impressions": impressions,
        "clicks": clicks,
        "conversion_orders": orders,
        "ctr": _ratio(clicks, impressions),
        "cpm": _ratio(spend * Decimal("1000"), impressions, "0.01"),
        "cpc": _ratio(spend, clicks, "0.01"),
        "conversion_rate": _ratio(orders, clicks),
        "cpa": _ratio(spend, orders, "0.01"),
        "average_order_value": _ratio(revenue, orders, "0.01"),
    }


@router.get("/plans")
def get_plan_business_analytics(
    account_id: int | None = None,
    status: str | None = None,
    is_mock: bool = True,
    db: Session = Depends(get_db),
):
    """Read-only account and plan performance summary for current stored windows."""
    query = (
        select(AdPlan, AdvertiserAccount.account_name)
        .join(AdvertiserAccount, AdvertiserAccount.id == AdPlan.account_id)
        .order_by(AdPlan.account_id, AdPlan.spend.desc(), AdPlan.id)
    )
    query = query.where(AdPlan.is_mock.is_(is_mock))
    if account_id is not None:
        if account_id < 1:
            raise HTTPException(status_code=422, detail="account_id 必须大于 0")
        query = query.where(AdPlan.account_id == account_id)
    if status:
        status = status.strip().upper()
        if status not in {"RUNNING", "PAUSED"}:
            raise HTTPException(status_code=422, detail="status 仅支持 RUNNING 或 PAUSED")
        query = query.where(AdPlan.status == status)

    rows = db.execute(query).all()
    now = datetime.now(timezone.utc)
    account_groups: dict[int, dict] = {}
    plan_items = []

    for plan, account_name in rows:
        spend = Decimal(plan.spend or 0)
        revenue = Decimal(plan.revenue or 0)
        updated_at = plan.data_updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        age_minutes = max(0, int((now - updated_at).total_seconds() // 60))
        freshness = "STALE" if age_minutes > DEFAULT_FRESHNESS_MINUTES else "FRESH"

        group = account_groups.setdefault(plan.account_id, {
            "account_id": plan.account_id,
            "account_name": account_name,
            "plan_count": 0,
            "running_plan_count": 0,
            "total_spend": Decimal("0"),
            "total_revenue": Decimal("0"),
            "impressions": 0,
            "clicks": 0,
            "conversion_orders": 0,
        })
        group["plan_count"] += 1
        group["running_plan_count"] += int(plan.status == "RUNNING")
        group["total_spend"] += spend
        group["total_revenue"] += revenue
        group["impressions"] += int(plan.impressions or 0)
        group["clicks"] += int(plan.clicks or 0)
        group["conversion_orders"] += int(plan.conversion_orders or 0)

        plan_items.append({
            "id": plan.id,
            "account_id": plan.account_id,
            "account_name": account_name,
            "plan_id": plan.plan_id,
            "plan_name": plan.plan_name,
            "product_name": plan.product_name,
            "product_id": plan.product_id,
            "status": plan.status,
            "spend": spend,
            "revenue": revenue,
            "roi": _roi(revenue, spend),
            **_ad_metrics(
                spend, revenue, int(plan.impressions or 0),
                int(plan.clicks or 0), int(plan.conversion_orders or 0),
            ),
            "stat_window": plan.stat_window,
            "data_updated_at": updated_at,
            "data_age_minutes": age_minutes,
            "data_freshness": freshness,
        })

    account_items = []
    total_spend = Decimal("0")
    total_revenue = Decimal("0")
    total_plans = 0
    total_running = 0
    for group in account_groups.values():
        group["overall_roi"] = _roi(group["total_revenue"], group["total_spend"])
        group.update(_ad_metrics(
            group["total_spend"], group["total_revenue"],
            group["impressions"], group["clicks"], group["conversion_orders"],
        ))
        total_spend += group["total_spend"]
        total_revenue += group["total_revenue"]
        total_plans += group["plan_count"]
        total_running += group["running_plan_count"]
        account_items.append(group)

    return {
        "stat_window": "CURRENT_STORED_WINDOW",
        "freshness_threshold_minutes": DEFAULT_FRESHNESS_MINUTES,
        "summary": {
            "account_count": len(account_items),
            "plan_count": total_plans,
            "running_plan_count": total_running,
            "total_spend": total_spend,
            "total_revenue": total_revenue,
            "overall_roi": _roi(total_revenue, total_spend),
            **_ad_metrics(
                total_spend, total_revenue,
                sum(item["impressions"] for item in account_items),
                sum(item["clicks"] for item in account_items),
                sum(item["conversion_orders"] for item in account_items),
            ),
        },
        "accounts": account_items,
        "plans": plan_items,
        "read_only": True,
    }


@router.get("/snapshots")
def get_metric_snapshots(
    account_id: int | None = None,
    ad_plan_id: int | None = None,
    plan_id: str | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: int = 1000,
    is_mock: bool = True,
    db: Session = Depends(get_db),
):
    """Return raw historical observations; no cumulative-to-increment conversion is performed."""
    if account_id is not None and account_id < 1:
        raise HTTPException(status_code=422, detail="account_id 必须大于 0")
    if limit < 1 or limit > 10000:
        raise HTTPException(status_code=422, detail="limit 必须在 1 到 10000 之间")
    if start_at is None:
        start_at = datetime.now(timezone.utc) - timedelta(days=7)
    if end_at is None:
        end_at = datetime.now(timezone.utc)
    if start_at.tzinfo is not None:
        start_at = start_at.astimezone(timezone.utc).replace(tzinfo=None)
    if end_at.tzinfo is not None:
        end_at = end_at.astimezone(timezone.utc).replace(tzinfo=None)
    if start_at > end_at:
        raise HTTPException(status_code=422, detail="start_at 不能晚于 end_at")

    query = (
        select(MetricSnapshot, AdvertiserAccount.account_name, AdPlan.plan_name)
        .join(AdvertiserAccount, AdvertiserAccount.id == MetricSnapshot.account_id)
        .join(AdPlan, AdPlan.id == MetricSnapshot.ad_plan_id)
        .where(MetricSnapshot.captured_at >= start_at, MetricSnapshot.captured_at <= end_at)
    )
    query = query.where(MetricSnapshot.is_mock.is_(is_mock))
    count_query = (
        select(func.count(MetricSnapshot.id))
        .where(
            MetricSnapshot.captured_at >= start_at,
            MetricSnapshot.captured_at <= end_at,
            MetricSnapshot.is_mock.is_(is_mock),
        )
    )
    if account_id is not None:
        query = query.where(MetricSnapshot.account_id == account_id)
        count_query = count_query.where(MetricSnapshot.account_id == account_id)
    if ad_plan_id is not None:
        if ad_plan_id < 1:
            raise HTTPException(status_code=422, detail="ad_plan_id 必须大于 0")
        query = query.where(MetricSnapshot.ad_plan_id == ad_plan_id)
        count_query = count_query.where(MetricSnapshot.ad_plan_id == ad_plan_id)
    if plan_id:
        normalized_plan_id = plan_id.strip()
        if not normalized_plan_id:
            raise HTTPException(status_code=422, detail="plan_id 不能为空")
        query = query.where(MetricSnapshot.plan_id == normalized_plan_id)
        count_query = count_query.where(MetricSnapshot.plan_id == normalized_plan_id)

    total = db.scalar(count_query) or 0
    rows = db.execute(query.order_by(MetricSnapshot.captured_at.asc(), MetricSnapshot.id.asc()).limit(limit)).all()
    items = []
    for snapshot, account_name, plan_name in rows:
        items.append({
            "id": snapshot.id,
            "account_id": snapshot.account_id,
            "account_name": account_name,
            "ad_plan_id": snapshot.ad_plan_id,
            "plan_id": snapshot.plan_id,
            "plan_name": plan_name,
            "stat_window": snapshot.stat_window,
            "spend": snapshot.spend,
            "revenue": snapshot.revenue,
            "roi": _roi(Decimal(snapshot.revenue or 0), Decimal(snapshot.spend or 0)),
            **_ad_metrics(
                Decimal(snapshot.spend or 0), Decimal(snapshot.revenue or 0),
                int(snapshot.impressions or 0), int(snapshot.clicks or 0),
                int(snapshot.conversion_orders or 0),
            ),
            "source_updated_at": snapshot.source_updated_at,
            "captured_at": snapshot.captured_at,
            "capture_bucket": snapshot.capture_bucket,
            "quality_status": snapshot.quality_status,
            "quality_flags": snapshot.quality_flags or [],
            "is_mock": snapshot.is_mock,
        })
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "start_at": start_at,
        "end_at": end_at,
        "read_only": True,
        "metric_semantics": "RAW_CUMULATIVE_OBSERVATIONS",
    }


@router.get("/products")
def get_product_business_analytics(
    account_id: int | None = None,
    status: str | None = None,
    is_mock: bool = True,
    db: Session = Depends(get_db),
):
    """Aggregate linked product, ad-plan, store, and currently effective cost data.

    Product sales/order metrics are intentionally omitted until a trusted platform
    ingestion source is connected. Advertising metrics are current stored plan values.
    """
    from app.models import (
        AccountProduct,
        AdvertiserAccount,
        Product,
        ProductCost,
        Store,
        StoreProduct,
    )

    if account_id is not None and account_id < 1:
        raise HTTPException(status_code=422, detail="account_id 必须大于 0")
    if status:
        status = status.strip().upper()
        if status not in {"RUNNING", "PAUSED"}:
            raise HTTPException(status_code=422, detail="status 仅支持 RUNNING 或 PAUSED")

    products_query = (
        select(Product)
        .join(StoreProduct, StoreProduct.product_id == Product.id)
        .join(Store, Store.id == StoreProduct.store_id)
        .where(
            Store.login_account_id.is_not(None),
            Store.is_mock.is_(is_mock),
            Product.is_mock.is_(is_mock),
        )
        .distinct()
        .order_by(Product.id.desc())
    )
    if account_id is not None:
        products_query = products_query.join(
            AccountProduct, AccountProduct.product_id == Product.id
        ).where(
            AccountProduct.account_id == account_id,
            AccountProduct.status == "ACTIVE",
        )
    products = list(db.scalars(products_query).all())
    product_ids = [product.id for product in products]
    if not product_ids:
        return {
            "summary": {
                "product_count": 0, "products_with_cost": 0,
                "total_spend": Decimal("0"), "total_revenue": Decimal("0"),
                "overall_roi": None, "impressions": 0, "clicks": 0,
                "conversion_orders": 0, "ctr": None, "cpm": None, "cpc": None,
                "conversion_rate": None, "cpa": None, "average_order_value": None,
            },
            "items": [],
            "read_only": True,
            "sales_metrics_available": False,
            "metric_semantics": "CURRENT_STORED_AD_PLAN_WINDOW",
        }

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cost_rows = db.scalars(
        select(ProductCost).where(
            ProductCost.product_id.in_(product_ids),
            ProductCost.effective_from <= now,
            (ProductCost.effective_to.is_(None)) | (ProductCost.effective_to > now),
        ).order_by(ProductCost.version.desc())
    ).all()
    current_costs = {}
    for cost in cost_rows:
        current_costs.setdefault(cost.product_id, cost)

    store_rows = db.execute(
        select(StoreProduct, Store)
        .join(Store, Store.id == StoreProduct.store_id)
        .where(StoreProduct.product_id.in_(product_ids), Store.is_mock.is_(is_mock))
        .order_by(Store.store_name)
    ).all()
    stores_by_product: dict[int, list[dict]] = {}
    for link, store in store_rows:
        stores_by_product.setdefault(link.product_id, []).append({
            "store_id": store.id,
            "store_name": store.store_name,
            "listing_status": link.listing_status,
            "is_mock": store.is_mock,
        })

    plan_query = (
        select(
            AdPlan.product_id,
            func.count(AdPlan.id),
            func.sum(AdPlan.spend),
            func.sum(AdPlan.revenue),
            func.sum(AdPlan.impressions),
            func.sum(AdPlan.clicks),
            func.sum(AdPlan.conversion_orders),
            func.max(AdPlan.is_mock),
        )
        .where(AdPlan.product_id.in_(product_ids), AdPlan.is_mock.is_(is_mock))
        .group_by(AdPlan.product_id)
    )
    if account_id is not None:
        plan_query = plan_query.where(AdPlan.account_id == account_id)
    if status:
        plan_query = plan_query.where(AdPlan.status == status)
    plan_metrics = {}
    for product_id, count, spend, revenue, impressions, clicks, orders, has_mock in db.execute(plan_query).all():
        plan_metrics[product_id] = {
            "plan_count": count or 0,
            "spend": Decimal(spend or 0),
            "revenue": Decimal(revenue or 0),
            "impressions": int(impressions or 0),
            "clicks": int(clicks or 0),
            "conversion_orders": int(orders or 0),
            "has_mock_data": bool(has_mock),
        }

    account_query = (
        select(AccountProduct.product_id, AdvertiserAccount.account_name)
        .join(AdvertiserAccount, AdvertiserAccount.id == AccountProduct.account_id)
        .where(
            AccountProduct.product_id.in_(product_ids),
            AccountProduct.status == "ACTIVE",
            AdvertiserAccount.is_mock.is_(is_mock),
        )
    )
    if account_id is not None:
        account_query = account_query.where(AccountProduct.account_id == account_id)
    accounts_by_product: dict[int, list[str]] = {}
    for pid, name in db.execute(account_query).all():
        accounts_by_product.setdefault(pid, []).append(name)

    items = []
    total_spend = Decimal("0")
    total_revenue = Decimal("0")
    products_with_cost = 0
    for product in products:
        metrics = plan_metrics.get(product.id, {
            "plan_count": 0, "spend": Decimal("0"),
            "revenue": Decimal("0"), "impressions": 0, "clicks": 0,
            "conversion_orders": 0, "has_mock_data": False,
        })
        cost = current_costs.get(product.id)
        if cost:
            products_with_cost += 1
        total_spend += metrics["spend"]
        total_revenue += metrics["revenue"]
        direct_unit_cost = None
        if cost:
            direct_unit_cost = (
                Decimal(cost.purchase_cost or 0)
                + Decimal(cost.packaging_cost or 0)
                + Decimal(cost.shipping_cost or 0)
                + Decimal(cost.other_cost or 0)
            )
        items.append({
            "product_id": product.id,
            "product_name": product.product_name,
            "external_product_id": product.external_product_id,
            "category": product.category,
            "product_status": product.status,
            "is_mock": product.is_mock,
            "stores": stores_by_product.get(product.id, []),
            "advertiser_accounts": accounts_by_product.get(product.id, []),
            "plan_count": metrics["plan_count"],
            "spend": metrics["spend"],
            "revenue": metrics["revenue"],
            "roi": _roi(metrics["revenue"], metrics["spend"]),
            **_ad_metrics(
                metrics["spend"], metrics["revenue"], metrics["impressions"],
                metrics["clicks"], metrics["conversion_orders"],
            ),
            "has_mock_data": metrics["has_mock_data"],
            "cost_version": cost.version if cost else None,
            "purchase_cost": cost.purchase_cost if cost else None,
            "packaging_cost": cost.packaging_cost if cost else None,
            "shipping_cost": cost.shipping_cost if cost else None,
            "other_cost": cost.other_cost if cost else None,
            "direct_unit_cost": direct_unit_cost,
            "platform_commission_rate": cost.platform_commission_rate if cost else None,
            "cost_effective_from": cost.effective_from if cost else None,
            "cost_effective_to": cost.effective_to if cost else None,
            "cost_available": cost is not None,
            "sales_metrics_available": False,
        })

    return {
        "summary": {
            "product_count": len(items),
            "products_with_cost": products_with_cost,
            "total_spend": total_spend,
            "total_revenue": total_revenue,
            "overall_roi": _roi(total_revenue, total_spend),
            **_ad_metrics(
                total_spend, total_revenue,
                sum(item["impressions"] for item in items),
                sum(item["clicks"] for item in items),
                sum(item["conversion_orders"] for item in items),
            ),
        },
        "items": items,
        "read_only": True,
        "sales_metrics_available": False,
        "metric_semantics": "CURRENT_STORED_AD_PLAN_WINDOW",
    }
