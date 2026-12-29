from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from app.api.analytics import get_plan_business_analytics
from app.models import AdPlan, OperationLog


def test_analytics_aggregates_weighted_roi_and_account_totals(db_session, account, plan):
    second = AdPlan(
        account_id=account.id,
        plan_id="PLAN-TEST-002",
        plan_name="第二条测试计划",
        product_name="测试商品二",
        status="PAUSED",
        spend=Decimal("100.00"),
        revenue=Decimal("300.00"),
        roi=Decimal("3.0000"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=True,
    )
    db_session.add(second)
    db_session.commit()

    result = get_plan_business_analytics(db=db_session)

    assert result["summary"]["plan_count"] == 2
    assert result["summary"]["running_plan_count"] == 1
    assert result["summary"]["total_spend"] == Decimal("300.00")
    assert result["summary"]["total_revenue"] == Decimal("500.00")
    assert result["summary"]["overall_roi"] == Decimal("1.6667")
    assert result["accounts"][0]["overall_roi"] == Decimal("1.6667")
    assert result["read_only"] is True
    assert db_session.query(OperationLog).count() == 0


def test_analytics_filters_by_account_and_status(db_session, account, plan):
    result = get_plan_business_analytics(
        account_id=account.id,
        status="RUNNING",
        db=db_session,
    )

    assert len(result["plans"]) == 1
    assert result["plans"][0]["plan_id"] == plan.plan_id
    assert result["summary"]["plan_count"] == 1


def test_analytics_marks_stale_plan_data(db_session, account, plan):
    plan.data_updated_at = utc_now() - timedelta(hours=1)

    result = get_plan_business_analytics(db=db_session)

    assert result["plans"][0]["data_freshness"] == "STALE"
    assert result["plans"][0]["data_age_minutes"] >= 60


def test_analytics_returns_null_roi_when_spend_is_zero(db_session, account, plan):
    plan.spend = Decimal("0.00")
    plan.revenue = Decimal("50.00")

    result = get_plan_business_analytics(db=db_session)

    assert result["summary"]["overall_roi"] is None


def test_analytics_empty_result_is_well_formed(db_session):
    result = get_plan_business_analytics(db=db_session)

    assert result["summary"]["account_count"] == 0
    assert result["summary"]["plan_count"] == 0
    assert result["summary"]["overall_roi"] is None
    assert result["accounts"] == []
    assert result["plans"] == []

def test_product_analytics_joins_store_cost_and_linked_ad_plan(db_session, account, plan):
    from app.models import (
        AccountProduct,
        Product,
        ProductCost,
        QianchuanLoginAccount,
        Store,
        StoreProduct,
    )
    from app.api.analytics import get_product_business_analytics

    login = QianchuanLoginAccount(
        login_name="analytics-login",
        display_name="经营分析测试登录",
        is_mock=True,
    )
    db_session.add(login)
    db_session.flush()
    store = Store(
        platform="QIANCHUAN",
        external_store_id="STORE-ANALYTICS-001",
        store_name="经营分析测试店铺",
        login_account_id=login.id,
        status="ACTIVE",
        is_mock=True,
    )
    product = Product(
        platform="QIANCHUAN",
        external_product_id="PRODUCT-ANALYTICS-001",
        product_name="经营分析测试商品",
        category="测试分类",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add_all([store, product])
    db_session.flush()
    db_session.add(StoreProduct(
        store_id=store.id,
        product_id=product.id,
        listing_status="ACTIVE",
    ))
    db_session.add(AccountProduct(
        account_id=account.id,
        product_id=product.id,
        status="ACTIVE",
    ))
    plan.product_id = product.id
    plan.impressions = 10000
    plan.clicks = 300
    plan.conversion_orders = 12
    db_session.add(ProductCost(
        product_id=product.id,
        version=1,
        purchase_cost=Decimal("20.00"),
        packaging_cost=Decimal("2.00"),
        shipping_cost=Decimal("3.00"),
        platform_commission_rate=Decimal("0.05000"),
        other_cost=Decimal("1.00"),
        effective_from=utc_now() - timedelta(days=1),
        effective_to=None,
    ))
    db_session.commit()

    result = get_product_business_analytics(account_id=account.id, db=db_session)

    assert result["summary"]["product_count"] == 1
    assert result["summary"]["products_with_cost"] == 1
    item = result["items"][0]
    assert item["product_name"] == "经营分析测试商品"
    assert item["plan_count"] == 1
    assert item["spend"] == Decimal("200.00")
    assert item["revenue"] == Decimal("200.00")
    assert item["impressions"] == 10000
    assert item["clicks"] == 300
    assert item["conversion_orders"] == 12
    assert item["ctr"] == Decimal("0.0300")
    assert item["cpm"] == Decimal("20.00")
    assert item["direct_unit_cost"] == Decimal("26.00")
    assert item["platform_commission_rate"] == Decimal("0.05000")
    assert item["stores"][0]["store_name"] == "经营分析测试店铺"
    assert item["sales_metrics_available"] is False
    assert result["read_only"] is True


def test_product_analytics_does_not_invent_sales_metrics_or_include_unlinked_products(db_session):
    from app.models import Product
    from app.api.analytics import get_product_business_analytics

    db_session.add(Product(
        platform="QIANCHUAN",
        external_product_id="PRODUCT-UNLINKED",
        product_name="未关联店铺的商品",
        is_mock=True,
    ))
    db_session.commit()

    result = get_product_business_analytics(db=db_session)

    assert result["items"] == []
    assert result["summary"]["product_count"] == 0
    assert result["sales_metrics_available"] is False

def test_plan_can_be_linked_to_product_owned_by_same_advertiser_account(db_session, account, plan):
    from app.api.plans import link_plan_product
    from app.schemas.plans import PlanProductLinkUpdate
    from app.models import AccountProduct, Product, QianchuanLoginAccount, Store, StoreProduct

    login = QianchuanLoginAccount(login_name="plan-link-login", display_name="计划关联登录", is_mock=True)
    db_session.add(login)
    db_session.flush()
    store = Store(platform="QIANCHUAN", external_store_id="STORE-PLAN-LINK", store_name="计划关联店铺", login_account_id=login.id, is_mock=True)
    db_session.add(store)
    db_session.flush()
    product = Product(
        platform="QIANCHUAN",
        external_product_id="PRODUCT-PLAN-LINK",
        product_name="计划关联测试商品",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(product)
    db_session.flush()
    db_session.add_all([
        AccountProduct(account_id=account.id, product_id=product.id, status="ACTIVE"),
        StoreProduct(store_id=store.id, product_id=product.id, listing_status="ACTIVE"),
    ])
    db_session.flush()

    result = link_plan_product(
        plan_record_id=plan.id,
        payload=PlanProductLinkUpdate(product_id=product.id),
        db=db_session,
    )

    assert result.product_id == product.id


def test_plan_product_link_rejects_product_not_associated_with_plan_account(db_session, account, plan):
    from fastapi import HTTPException
    import pytest
    from app.api.plans import link_plan_product
    from app.schemas.plans import PlanProductLinkUpdate
    from app.models import Product, QianchuanLoginAccount, Store, StoreProduct

    login = QianchuanLoginAccount(login_name="plan-link-invalid-login", display_name="计划关联登录二", is_mock=True)
    db_session.add(login)
    db_session.flush()
    store = Store(platform="QIANCHUAN", external_store_id="STORE-PLAN-LINK-INVALID", store_name="计划关联店铺二", login_account_id=login.id, is_mock=True)
    db_session.add(store)
    db_session.flush()
    product = Product(
        platform="QIANCHUAN",
        external_product_id="PRODUCT-PLAN-LINK-INVALID",
        product_name="未关联账户商品",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(product)
    db_session.flush()
    db_session.add(StoreProduct(store_id=store.id, product_id=product.id, listing_status="ACTIVE"))
    db_session.flush()

    with pytest.raises(HTTPException) as exc:
        link_plan_product(
            plan_record_id=plan.id,
            payload=PlanProductLinkUpdate(product_id=product.id),
            db=db_session,
        )

    assert exc.value.status_code == 422



def test_plan_analytics_defaults_to_mock_and_can_query_real_source(db_session, account, plan):
    real_plan = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL-ANALYTICS",
        plan_name="真实平台计划",
        product_name="真实商品",
        status="RUNNING",
        spend=Decimal("50.00"),
        revenue=Decimal("25.00"),
        roi=Decimal("0.5000"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=False,
    )
    db_session.add(real_plan)
    db_session.flush()

    mock_result = get_plan_business_analytics(db=db_session)
    real_result = get_plan_business_analytics(db=db_session, is_mock=False)

    assert [item["plan_id"] for item in mock_result["plans"]] == [plan.plan_id]
    assert [item["plan_id"] for item in real_result["plans"]] == ["PLAN-REAL-ANALYTICS"]


def test_snapshot_query_defaults_to_mock_source(db_session, account, plan):
    from app.models import MetricSnapshot
    from app.api.analytics import get_metric_snapshots

    now = utc_now()
    real_plan = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL-SNAPSHOT",
        plan_name="真实快照计划",
        status="RUNNING",
        spend=Decimal("10.00"),
        revenue=Decimal("5.00"),
        roi=Decimal("0.5000"),
        stat_window="TODAY",
        data_updated_at=now,
        is_mock=False,
    )
    db_session.add(real_plan)
    db_session.flush()
    for current_plan in (plan, real_plan):
        db_session.add(MetricSnapshot(
            account_id=account.id,
            ad_plan_id=current_plan.id,
            plan_id=current_plan.plan_id,
            stat_window="TODAY",
            spend=Decimal("10.00"),
            revenue=Decimal("5.00"),
            roi=Decimal("0.5000"),
            source_updated_at=now,
            captured_at=now,
            capture_bucket=now.replace(minute=0, second=0, microsecond=0),
            quality_status="OK",
            quality_flags=[],
            is_mock=current_plan.is_mock,
        ))
    db_session.flush()

    mock_result = get_metric_snapshots(db=db_session)
    real_result = get_metric_snapshots(db=db_session, is_mock=False)

    assert [item["plan_id"] for item in mock_result["items"]] == [plan.plan_id]
    assert [item["plan_id"] for item in real_result["items"]] == [real_plan.plan_id]



def test_plan_analytics_calculates_ctr_cpm_cpc_cvr_cpa_and_aov(db_session, plan):
    plan.spend = Decimal("100.00")
    plan.revenue = Decimal("300.00")
    plan.impressions = 10000
    plan.clicks = 250
    plan.conversion_orders = 10

    result = get_plan_business_analytics(db=db_session)
    summary = result["summary"]
    item = result["plans"][0]

    assert summary["impressions"] == 10000
    assert summary["clicks"] == 250
    assert summary["conversion_orders"] == 10
    assert summary["ctr"] == Decimal("0.0250")
    assert summary["cpm"] == Decimal("10.00")
    assert summary["cpc"] == Decimal("0.40")
    assert summary["conversion_rate"] == Decimal("0.0400")
    assert summary["cpa"] == Decimal("10.00")
    assert summary["average_order_value"] == Decimal("30.00")
    assert item["ctr"] == summary["ctr"]
    assert item["cpm"] == summary["cpm"]


def test_plan_analytics_returns_null_unit_metrics_for_zero_denominators(db_session, plan):
    plan.spend = Decimal("0.00")
    plan.revenue = Decimal("0.00")
    plan.impressions = 0
    plan.clicks = 0
    plan.conversion_orders = 0

    result = get_plan_business_analytics(db=db_session)
    item = result["plans"][0]

    assert item["ctr"] is None
    assert item["cpm"] is None
    assert item["cpc"] is None
    assert item["conversion_rate"] is None
    assert item["cpa"] is None
    assert item["average_order_value"] is None
