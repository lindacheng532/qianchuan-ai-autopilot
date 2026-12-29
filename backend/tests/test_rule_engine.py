from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import select

from app.models import AlertEvent, OperationLog
from app.services.rule_engine import evaluate_enabled_rules


def test_roi_below_threshold_creates_alert_without_execution(db_session, plan, rule):
    result = evaluate_enabled_rules(db_session)

    alerts = db_session.scalars(select(AlertEvent)).all()
    assert result["plans_checked"] == 1
    assert result["alerts_created"] == 1
    assert result["execution_mode"] == "ALERT_ONLY"
    assert len(alerts) == 1
    assert alerts[0].status == "OPEN"
    assert "不执行真实暂停" in alerts[0].message
    assert plan.status == "RUNNING"
    assert rule.auto_execute is False


def test_roi_equal_to_strict_lt_threshold_does_not_alert(db_session, plan, rule):
    plan.roi = Decimal("1.5000")

    result = evaluate_enabled_rules(db_session)

    assert result["alerts_created"] == 0
    assert db_session.scalars(select(AlertEvent)).all() == []


def test_spend_below_minimum_does_not_alert(db_session, plan, rule):
    plan.spend = Decimal("99.99")

    result = evaluate_enabled_rules(db_session)

    assert result["alerts_created"] == 0


def test_stale_data_skips_roi_and_creates_stale_alert(db_session, plan, rule):
    plan.data_updated_at = utc_now() - timedelta(minutes=45)

    result = evaluate_enabled_rules(db_session)

    alerts = db_session.scalars(select(AlertEvent)).all()
    assert result["stale_data_skipped"] == 1
    assert result["alerts_created"] == 1
    assert alerts[0].title.startswith("数据过期：")
    assert "已跳过 ROI 判断" in alerts[0].message
    assert plan.status == "RUNNING"


def test_existing_open_alert_is_deduplicated(db_session, plan, rule):
    evaluate_enabled_rules(db_session)
    result = evaluate_enabled_rules(db_session)

    alerts = db_session.scalars(select(AlertEvent)).all()
    assert result["alerts_created"] == 0
    assert len(alerts) == 1


def test_rule_scope_excludes_unselected_plan(db_session, plan, rule):
    rule.ad_plan_ids = [plan.id + 100]

    result = evaluate_enabled_rules(db_session)

    assert result["plans_checked"] == 0
    assert result["alerts_created"] == 0



def test_mock_rule_ignores_real_plan(db_session, account, rule):
    from app.models import AdPlan

    real_plan = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL-001",
        plan_name="真实平台计划",
        status="RUNNING",
        spend=Decimal("300.00"),
        revenue=Decimal("100.00"),
        roi=Decimal("0.3333"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=False,
    )
    db_session.add(real_plan)
    db_session.flush()
    rule.ad_plan_ids = [real_plan.id]

    result = evaluate_enabled_rules(db_session)

    assert result["plans_checked"] == 0
    assert result["alerts_created"] == 0


def test_real_rule_only_evaluates_real_plan(db_session, account):
    from app.models import AdPlan, MonitorRule

    real_plan = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL-002",
        plan_name="真实平台计划二",
        status="RUNNING",
        spend=Decimal("300.00"),
        revenue=Decimal("100.00"),
        roi=Decimal("0.3333"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=False,
    )
    real_rule = MonitorRule(
        name="真实数据 ROI 规则",
        interval_minutes=10,
        stat_window="TODAY",
        min_spend=Decimal("100.00"),
        roi_operator="LT",
        roi_threshold=Decimal("1.5000"),
        action_type="PAUSE",
        enabled=True,
        auto_execute=False,
        is_mock=False,
        data_max_age_minutes=30,
        cooldown_minutes=60,
        priority=10,
    )
    db_session.add_all([real_plan, real_rule])
    db_session.flush()

    result = evaluate_enabled_rules(db_session)

    assert result["plans_checked"] == 1
    assert result["alerts_created"] == 1



def test_mock_auto_execute_pauses_plan_and_writes_audit_log(db_session, plan, rule):
    rule.auto_execute = True

    result = evaluate_enabled_rules(db_session)

    logs = db_session.scalars(select(OperationLog)).all()
    assert result["alerts_created"] == 1
    assert result["plans_auto_paused"] == 1
    assert result["execution_mode"] == "MOCK_AUTO_PAUSE"
    assert plan.status == "PAUSED"
    assert len(logs) == 1
    assert logs[0].operation == "AUTO_PAUSE"
    assert logs[0].result == "SUCCESS"
    assert logs[0].detail["is_mock"] is True
    assert logs[0].detail["new_status"] == "PAUSED"
    assert logs[0].detail["effect_tracking"]["status"] == "PENDING"
    assert logs[0].detail["effect_tracking"]["before"]["status"] == "RUNNING"
    assert logs[0].detail["effect_tracking"]["after_action"]["status"] == "PAUSED"


def test_real_rule_never_auto_pauses_real_plan(db_session, account):
    from app.models import AdPlan, MonitorRule

    account.is_mock = False
    real_plan = AdPlan(
        account_id=account.id,
        plan_id="PLAN-REAL-AUTO-001",
        plan_name="真实平台计划自动暂停隔离测试",
        status="RUNNING",
        spend=Decimal("300.00"),
        revenue=Decimal("100.00"),
        roi=Decimal("0.3333"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=False,
    )
    real_rule = MonitorRule(
        name="真实规则禁止自动执行",
        interval_minutes=10,
        stat_window="TODAY",
        min_spend=Decimal("100.00"),
        roi_operator="LT",
        roi_threshold=Decimal("1.5000"),
        action_type="PAUSE",
        enabled=True,
        auto_execute=True,
        is_mock=False,
        data_max_age_minutes=30,
        cooldown_minutes=60,
        priority=10,
    )
    db_session.add_all([real_plan, real_rule])
    db_session.flush()

    result = evaluate_enabled_rules(db_session)

    assert result["plans_auto_paused"] == 0
    assert real_plan.status == "RUNNING"
    assert db_session.scalars(select(OperationLog)).all() == []



def test_mock_auto_reduce_budget_and_write_audit_log(db_session, plan, rule):
    plan.daily_budget = Decimal("500.00")
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True
    rule.budget_decrease_percent = Decimal("20.00")
    rule.min_daily_budget = Decimal("100.00")

    result = evaluate_enabled_rules(db_session)

    logs = db_session.scalars(select(OperationLog)).all()
    assert result["plans_budget_reduced"] == 1
    assert result["plans_auto_paused"] == 0
    assert plan.status == "RUNNING"
    assert plan.daily_budget == Decimal("400.00")
    assert len(logs) == 1
    assert logs[0].operation == "AUTO_BUDGET_DECREASE"
    assert logs[0].result == "SUCCESS"
    assert logs[0].detail["previous_daily_budget"] == "500.00"
    assert logs[0].detail["new_daily_budget"] == "400.00"
    assert logs[0].detail["is_mock"] is True
    assert logs[0].detail["impressions"] == plan.impressions
    assert logs[0].detail["clicks"] == plan.clicks
    assert logs[0].detail["conversion_orders"] == plan.conversion_orders
    assert logs[0].detail["effect_tracking"]["status"] == "PENDING"
    assert logs[0].detail["effect_tracking"]["before"]["daily_budget"] == "500.00"
    assert logs[0].detail["effect_tracking"]["after_action"]["daily_budget"] == "400.00"


def test_mock_auto_reduce_budget_respects_minimum(db_session, plan, rule):
    plan.daily_budget = Decimal("120.00")
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True
    rule.budget_decrease_percent = Decimal("50.00")
    rule.min_daily_budget = Decimal("100.00")

    result = evaluate_enabled_rules(db_session)

    assert result["plans_budget_reduced"] == 1
    assert plan.daily_budget == Decimal("100.00")
    alert = db_session.scalars(select(AlertEvent)).one()
    assert "已执行 Mock 自动降预算" in alert.message
    assert "¥120.00 → ¥100.00" in alert.message


def test_mock_auto_reduce_budget_cooldown_prevents_repeated_decrease(db_session, plan, rule):
    plan.daily_budget = Decimal("500.00")
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True
    rule.budget_decrease_percent = Decimal("20.00")
    rule.min_daily_budget = Decimal("100.00")
    evaluate_enabled_rules(db_session)

    result = evaluate_enabled_rules(db_session)

    logs = db_session.scalars(select(OperationLog)).all()
    assert result["plans_budget_reduced"] == 0
    assert plan.daily_budget == Decimal("400.00")
    assert len(logs) == 1


def test_real_plan_is_never_auto_budget_reduced(db_session, account):
    from app.models import AdPlan, MonitorRule

    account.is_mock = False
    real_plan = AdPlan(
        account_id=account.id, plan_id="PLAN-REAL-BUDGET-001", plan_name="真实平台预算隔离测试",
        status="RUNNING", spend=Decimal("300.00"), revenue=Decimal("100.00"),
        roi=Decimal("0.3333"), daily_budget=Decimal("500.00"), stat_window="TODAY",
        data_updated_at=utc_now(), is_mock=False,
    )
    real_rule = MonitorRule(
        name="真实规则禁止预算调整", interval_minutes=10, stat_window="TODAY",
        min_spend=Decimal("100.00"), roi_operator="LT", roi_threshold=Decimal("1.5000"),
        action_type="REDUCE_BUDGET", auto_execute=True, is_mock=False,
        data_max_age_minutes=30, cooldown_minutes=60, priority=10,
    )
    db_session.add_all([real_plan, real_rule])
    db_session.flush()

    result = evaluate_enabled_rules(db_session)

    assert result["plans_budget_reduced"] == 0
    assert real_plan.daily_budget == Decimal("500.00")
    assert db_session.scalars(select(OperationLog)).all() == []



def test_budget_cooldown_is_shared_across_rules_for_same_plan(db_session, plan, rule):
    from app.models import MonitorRule

    plan.daily_budget = Decimal("500.00")
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True
    rule.priority = 10
    rule.cooldown_minutes = 60
    rule.min_daily_budget = Decimal("100.00")
    db_session.flush()

    second_rule = MonitorRule(
        name="第二条预算优化规则",
        interval_minutes=10,
        stat_window="TODAY",
        min_spend=Decimal("100.00"),
        roi_operator="LT",
        roi_threshold=Decimal("2.0000"),
        action_type="REDUCE_BUDGET",
        budget_decrease_percent=Decimal("30.00"),
        min_daily_budget=Decimal("100.00"),
        enabled=True,
        auto_execute=True,
        is_mock=True,
        data_max_age_minutes=30,
        cooldown_minutes=60,
        priority=20,
    )
    db_session.add(second_rule)
    db_session.flush()

    first = evaluate_enabled_rules(db_session, rule_ids=[rule.id])
    second = evaluate_enabled_rules(db_session, rule_ids=[second_rule.id])

    logs = db_session.scalars(select(OperationLog)).all()
    assert first["plans_budget_reduced"] == 1
    assert second["plans_budget_reduced"] == 0
    assert second["plans_auto_action_skipped"] == 1
    assert plan.daily_budget == Decimal("400.00")
    assert len(logs) == 1


def test_only_highest_priority_matching_rule_can_act_on_one_plan(db_session, plan, rule):
    from app.models import MonitorRule

    plan.daily_budget = Decimal("500.00")
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True
    rule.priority = 10
    rule.budget_decrease_percent = Decimal("20.00")
    rule.min_daily_budget = Decimal("100.00")

    lower_priority_rule = MonitorRule(
        name="低优先级暂停规则",
        interval_minutes=10,
        stat_window="TODAY",
        min_spend=Decimal("100.00"),
        roi_operator="LT",
        roi_threshold=Decimal("2.0000"),
        action_type="PAUSE",
        enabled=True,
        auto_execute=True,
        is_mock=True,
        data_max_age_minutes=30,
        cooldown_minutes=60,
        priority=20,
    )
    db_session.add(lower_priority_rule)
    db_session.flush()

    result = evaluate_enabled_rules(db_session)

    logs = db_session.scalars(select(OperationLog)).all()
    assert result["plans_budget_reduced"] == 1
    assert result["plans_auto_paused"] == 0
    assert plan.daily_budget == Decimal("400.00")
    assert plan.status == "RUNNING"
    assert len(logs) == 1
    assert logs[0].operation == "AUTO_BUDGET_DECREASE"
    assert logs[0].detail["rule_id"] == rule.id


def test_auto_budget_alert_does_not_claim_success_when_budget_is_missing(db_session, plan, rule):
    plan.daily_budget = None
    rule.action_type = "REDUCE_BUDGET"
    rule.auto_execute = True

    result = evaluate_enabled_rules(db_session)

    alert = db_session.scalars(select(AlertEvent)).one()
    assert result["plans_budget_reduced"] == 0
    assert result["plans_auto_action_skipped"] == 1
    assert "未设置每日预算" in alert.message
    assert "已执行 Mock 自动优化动作" not in alert.message
