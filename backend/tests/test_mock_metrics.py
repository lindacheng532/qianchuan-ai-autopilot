from datetime import datetime, timedelta
from decimal import Decimal

from app.models import AdPlan
from app.services.mock_metrics import refresh_mock_plan_metrics


def test_refresh_advances_only_running_mock_plan_metrics(db_session, plan, account):
    now = datetime(2026, 12, 26, 10, 0, 0)
    plan.data_updated_at = now - timedelta(minutes=11)

    paused = AdPlan(
        account_id=account.id,
        plan_id="PLAN-PAUSED-MOCK",
        plan_name="暂停中的 Mock 计划",
        status="PAUSED",
        spend=Decimal("50.00"),
        revenue=Decimal("80.00"),
        roi=Decimal("1.6000"),
        stat_window="TODAY",
        data_updated_at=now - timedelta(minutes=11),
        is_mock=True,
    )
    non_mock = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL",
        plan_name="非 Mock 计划",
        status="RUNNING",
        spend=Decimal("300.00"),
        revenue=Decimal("450.00"),
        roi=Decimal("1.5000"),
        stat_window="TODAY",
        data_updated_at=now - timedelta(hours=2),
        is_mock=False,
    )
    db_session.add_all([paused, non_mock])
    db_session.flush()

    result = refresh_mock_plan_metrics(db_session, refreshed_at=now)

    db_session.refresh(plan)
    db_session.refresh(paused)
    db_session.refresh(non_mock)

    assert result == {
        "mock_plans_seen": 2,
        "plans_refreshed": 2,
        "running_plans_advanced": 1,
        "recent_plans_skipped": 0,
        "budget_limited_plans": 0,
        "budget_exhausted_plans": 0,
    }
    assert plan.spend == Decimal("201.00")
    assert plan.revenue == Decimal("201.50")
    assert plan.roi == Decimal("1.0025")
    assert plan.data_updated_at == now
    assert plan.impressions > plan.clicks >= plan.conversion_orders >= 0

    assert paused.spend == Decimal("50.00")
    assert paused.revenue == Decimal("80.00")
    assert paused.roi == Decimal("1.6000")
    assert paused.data_updated_at == now

    assert non_mock.spend == Decimal("300.00")
    assert non_mock.data_updated_at == now - timedelta(hours=2)


def test_refresh_is_idempotent_within_ten_minute_interval(db_session, plan):
    now = datetime(2026, 12, 26, 10, 0, 0)
    plan.data_updated_at = now - timedelta(minutes=11)
    original_spend = plan.spend
    original_revenue = plan.revenue

    first = refresh_mock_plan_metrics(db_session, refreshed_at=now)
    second = refresh_mock_plan_metrics(db_session, refreshed_at=now + timedelta(minutes=1))

    db_session.refresh(plan)
    assert first["plans_refreshed"] == 1
    assert second["plans_refreshed"] == 0
    assert second["recent_plans_skipped"] == 1
    assert plan.spend == original_spend + Decimal("1.00")
    assert plan.revenue == original_revenue + Decimal("1.50")
    assert plan.impressions > plan.clicks >= plan.conversion_orders >= 0
    assert plan.data_updated_at == now


def test_refresh_skips_recent_mock_source_data(db_session, plan):
    now = datetime(2026, 12, 26, 10, 0, 0)
    plan.data_updated_at = now - timedelta(minutes=5)
    original_spend = plan.spend

    result = refresh_mock_plan_metrics(db_session, refreshed_at=now)

    db_session.refresh(plan)
    assert result["plans_refreshed"] == 0
    assert result["recent_plans_skipped"] == 1
    assert plan.spend == original_spend
    assert plan.data_updated_at == now - timedelta(minutes=5)



def test_refresh_caps_spend_at_daily_budget_and_scales_revenue(db_session, plan):
    now = datetime(2026, 12, 26, 10, 0, 0)
    plan.spend = Decimal("200.00")
    plan.revenue = Decimal("200.00")
    plan.daily_budget = Decimal("200.50")
    plan.data_updated_at = now - timedelta(minutes=11)

    first = refresh_mock_plan_metrics(db_session, refreshed_at=now)
    db_session.refresh(plan)

    assert plan.spend == Decimal("200.50")
    assert plan.revenue == Decimal("200.75")
    assert first["budget_limited_plans"] == 1
    assert first["budget_exhausted_plans"] == 0

    second = refresh_mock_plan_metrics(db_session, refreshed_at=now + timedelta(minutes=10))
    db_session.refresh(plan)

    assert plan.spend == Decimal("200.50")
    assert plan.revenue == Decimal("200.75")
    assert second["budget_limited_plans"] == 1
    assert second["budget_exhausted_plans"] == 1



def test_mock_funnel_metrics_are_stable_and_scale_with_spend(db_session, plan):
    from app.services.mock_metrics import apply_mock_funnel_metrics

    plan.spend = Decimal("100.00")
    apply_mock_funnel_metrics(plan)
    first = (plan.impressions, plan.clicks, plan.conversion_orders)

    apply_mock_funnel_metrics(plan)
    second = (plan.impressions, plan.clicks, plan.conversion_orders)

    assert first == second
    assert plan.impressions > plan.clicks >= plan.conversion_orders > 0

    plan.spend = Decimal("200.00")
    apply_mock_funnel_metrics(plan)
    assert plan.impressions > first[0]
    assert plan.clicks > first[1]
    assert plan.conversion_orders >= first[2]



def test_mock_traffic_is_higher_during_simulated_peak_hours(db_session, plan):
    from app.services.mock_data.metrics import apply_mock_funnel_increment

    daytime = AdPlan(
        account_id=plan.account_id,
        plan_id="PLAN-TRAFFIC-COMPARE",
        plan_name="白天流量",
        spend=Decimal("0.00"),
        revenue=Decimal("0.00"),
        is_mock=True,
    )
    nighttime = AdPlan(
        account_id=plan.account_id,
        plan_id="PLAN-TRAFFIC-COMPARE",
        plan_name="夜间流量",
        spend=Decimal("0.00"),
        revenue=Decimal("0.00"),
        is_mock=True,
    )
    apply_mock_funnel_increment(daytime, Decimal("1.00"), datetime(2026, 12, 26, 4, 0))
    apply_mock_funnel_increment(nighttime, Decimal("1.00"), datetime(2026, 12, 25, 19, 0))

    assert daytime.impressions > nighttime.impressions
