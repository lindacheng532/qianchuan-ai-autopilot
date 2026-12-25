from datetime import datetime, timedelta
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
        data_updated_at=datetime.utcnow(),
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
    plan.data_updated_at = datetime.utcnow() - timedelta(hours=1)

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
