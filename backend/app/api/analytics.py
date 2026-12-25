from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdvertiserAccount, AdPlan

router = APIRouter(prefix="/analytics", tags=["analytics"])

# The business overview uses a clearly disclosed default freshness marker.
# Rule-specific freshness decisions remain the responsibility of the rule engine.
DEFAULT_FRESHNESS_MINUTES = 30


def _roi(revenue: Decimal, spend: Decimal) -> Decimal | None:
    if spend <= 0:
        return None
    return (revenue / spend).quantize(Decimal("0.0001"))


@router.get("/plans")
def get_plan_business_analytics(
    account_id: int | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    """Read-only account and plan performance summary for current stored windows."""
    query = (
        select(AdPlan, AdvertiserAccount.account_name)
        .join(AdvertiserAccount, AdvertiserAccount.id == AdPlan.account_id)
        .order_by(AdPlan.account_id, AdPlan.spend.desc(), AdPlan.id)
    )
    if account_id is not None:
        query = query.where(AdPlan.account_id == account_id)
    if account_id is not None and account_id < 1:
        raise HTTPException(status_code=422, detail="account_id 必须大于 0")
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
        })
        group["plan_count"] += 1
        group["running_plan_count"] += int(plan.status == "RUNNING")
        group["total_spend"] += spend
        group["total_revenue"] += revenue

        plan_items.append({
            "id": plan.id,
            "account_id": plan.account_id,
            "account_name": account_name,
            "plan_id": plan.plan_id,
            "plan_name": plan.plan_name,
            "product_name": plan.product_name,
            "status": plan.status,
            "spend": spend,
            "revenue": revenue,
            "roi": plan.roi,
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
        },
        "accounts": account_items,
        "plans": plan_items,
        "read_only": True,
    }
