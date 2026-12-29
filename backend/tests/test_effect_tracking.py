from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.time import utc_now
from app.models import OperationLog
from app.services.monitoring.effect_tracking import finalize_due_optimization_effects


def test_finalize_due_mock_optimization_effect_captures_after_metrics(db_session, plan):
    observed_after = utc_now() - timedelta(minutes=1)
    log = OperationLog(
        account_id=plan.account_id,
        plan_id=plan.plan_id,
        operation="AUTO_BUDGET_DECREASE",
        result="SUCCESS",
        detail={
            "is_mock": True,
            "effect_tracking": {
                "status": "PENDING",
                "observation_minutes": 60,
                "observe_after": observed_after.isoformat(),
                "before": {
                    "status": "RUNNING",
                    "daily_budget": "500.00",
                    "spend": "120.00",
                    "revenue": "180.00",
                    "roi": "1.5000",
                    "impressions": 10000,
                    "clicks": 300,
                    "conversion_orders": 12,
                },
                "after_action": {"status": "RUNNING", "daily_budget": "400.00"},
            },
        },
    )
    plan.daily_budget = Decimal("400.00")
    plan.spend = Decimal("130.00")
    plan.revenue = Decimal("208.00")
    plan.roi = Decimal("1.6000")
    plan.impressions = 11000
    plan.clicks = 330
    plan.conversion_orders = 14
    db_session.add(log)
    db_session.flush()

    result = finalize_due_optimization_effects(db_session, now=utc_now())

    db_session.refresh(log)
    tracking = log.detail["effect_tracking"]
    assert result == {"effects_completed": 1, "effects_plan_missing": 0}
    assert tracking["status"] == "COMPLETED"
    assert tracking["observation_minutes"] == 60
    assert tracking["after"]["daily_budget"] == "400.00"
    assert tracking["after"]["spend"] == "130.00"
    assert tracking["delta"]["spend"] == "10.00"
    assert tracking["delta"]["revenue"] == "28.00"
    assert tracking["delta"]["roi"] == "0.1000"
    assert tracking["delta"]["impressions"] == 1000
    assert tracking["delta"]["clicks"] == 30
    assert tracking["delta"]["conversion_orders"] == 2

    second_result = finalize_due_optimization_effects(db_session, now=utc_now())
    assert second_result == {"effects_completed": 0, "effects_plan_missing": 0}


def test_effect_tracking_waits_until_observation_window_is_due(db_session, plan):
    log = OperationLog(
        account_id=plan.account_id,
        plan_id=plan.plan_id,
        operation="AUTO_PAUSE",
        result="SUCCESS",
        detail={
            "is_mock": True,
            "effect_tracking": {
                "status": "PENDING",
                "observe_after": (utc_now() + timedelta(minutes=30)).isoformat(),
                "before": {"spend": "120.00"},
            },
        },
    )
    db_session.add(log)
    db_session.flush()

    result = finalize_due_optimization_effects(db_session, now=utc_now())

    db_session.refresh(log)
    assert result == {"effects_completed": 0, "effects_plan_missing": 0}
    assert log.detail["effect_tracking"]["status"] == "PENDING"


def test_effect_tracking_ignores_real_platform_logs(db_session, plan):
    log = OperationLog(
        account_id=plan.account_id,
        plan_id=plan.plan_id,
        operation="AUTO_PAUSE",
        result="SUCCESS",
        detail={
            "is_mock": False,
            "effect_tracking": {
                "status": "PENDING",
                "observe_after": (utc_now() - timedelta(minutes=1)).isoformat(),
                "before": {"spend": "120.00"},
            },
        },
    )
    db_session.add(log)
    db_session.flush()

    result = finalize_due_optimization_effects(db_session, now=utc_now())

    db_session.refresh(log)
    assert result == {"effects_completed": 0, "effects_plan_missing": 0}
    assert log.detail["effect_tracking"]["status"] == "PENDING"
