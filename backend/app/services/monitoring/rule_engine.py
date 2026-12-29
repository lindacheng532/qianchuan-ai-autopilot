from datetime import timedelta
from decimal import Decimal, ROUND_DOWN

from app.core.time import utc_now
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import AdPlan, AlertEvent, MonitorRule, OperationLog


def _alert_exists(db: Session, account_id: int, plan_id: str, rule_id: int, title: str, cooldown_minutes: int) -> bool:
    conditions = [AlertEvent.status == "OPEN"]
    if cooldown_minutes > 0:
        conditions.append(AlertEvent.created_at >= utc_now() - timedelta(minutes=cooldown_minutes))
    return db.scalar(
        select(AlertEvent.id).where(
            AlertEvent.account_id == account_id,
            AlertEvent.plan_id == plan_id,
            AlertEvent.rule_id == rule_id,
            AlertEvent.title == title,
            or_(*conditions),
        ).limit(1)
    ) is not None


def _budget_action_in_cooldown(db: Session, account_id: int, plan_id: str, rule: MonitorRule) -> bool:
    if rule.cooldown_minutes <= 0:
        return False
    cutoff = utc_now() - timedelta(minutes=rule.cooldown_minutes)
    recent_logs = db.scalars(
        select(OperationLog).where(
            OperationLog.account_id == account_id,
            OperationLog.plan_id == plan_id,
            OperationLog.operation == "AUTO_BUDGET_DECREASE",
            OperationLog.created_at >= cutoff,
        ).order_by(OperationLog.id.desc()).limit(20)
    ).all()
    return any(log.detail.get("rule_id") == rule.id for log in recent_logs)


def evaluate_enabled_rules(db: Session, rule_ids: list[int] | None = None) -> dict:
    rule_query = select(MonitorRule).where(MonitorRule.enabled.is_(True))
    if rule_ids is not None:
        if not rule_ids:
            return {
                "plans_checked": 0, "alerts_created": 0, "stale_data_skipped": 0,
                "plans_auto_paused": 0, "plans_budget_reduced": 0, "execution_mode": "ALERT_ONLY",
            }
        rule_query = rule_query.where(MonitorRule.id.in_(rule_ids))
    rules = db.scalars(rule_query.order_by(MonitorRule.priority.asc())).all()
    plans = db.scalars(select(AdPlan).where(AdPlan.status == "RUNNING")).all()
    checked = alerts_created = stale_data_skipped = plans_auto_paused = plans_budget_reduced = 0
    execution_modes: set[str] = set()

    for plan in plans:
        for rule in rules:
            # Source isolation is enforced again at execution time, not only by rule setup.
            if plan.is_mock != rule.is_mock:
                continue
            if rule.account_ids and plan.account_id not in rule.account_ids:
                continue
            if rule.ad_plan_ids and plan.id not in rule.ad_plan_ids:
                continue
            if plan.stat_window != rule.stat_window:
                continue
            checked += 1
            account = plan.account
            age_limit = utc_now() - timedelta(minutes=rule.data_max_age_minutes)

            if plan.data_updated_at < age_limit:
                stale_data_skipped += 1
                title = f"数据过期：{plan.plan_name}"
                if not _alert_exists(db, account.id, plan.plan_id, rule.id, title, rule.cooldown_minutes):
                    db.add(AlertEvent(
                        account_id=account.id, plan_id=plan.plan_id, rule_id=rule.id,
                        level="WARNING", title=title,
                        message=f"计划数据更新时间为 {plan.data_updated_at}，超过规则允许的数据时效 {rule.data_max_age_minutes} 分钟。已跳过 ROI 判断，不执行任何广告操作。",
                    ))
                    alerts_created += 1
                continue

            if plan.spend < rule.min_spend:
                continue

            matched = (
                plan.roi < rule.roi_threshold if rule.roi_operator == "LT"
                else plan.roi <= rule.roi_threshold if rule.roi_operator == "LTE"
                else plan.roi > rule.roi_threshold if rule.roi_operator == "GT"
                else plan.roi >= rule.roi_threshold if rule.roi_operator == "GTE"
                else False
            )
            if not matched:
                continue

            title = f"ROI 触发规则：{plan.plan_name}"
            if not _alert_exists(db, account.id, plan.plan_id, rule.id, title, rule.cooldown_minutes):
                db.add(AlertEvent(
                    account_id=account.id, plan_id=plan.plan_id, rule_id=rule.id,
                    level="WARNING", title=title,
                    message=(
                        f"统计周期：{plan.stat_window}；消耗：{plan.spend}；ROI：{plan.roi}；"
                        f"阈值：{rule.roi_operator} {rule.roi_threshold}。"
                        + ("已执行 Mock 自动优化动作。" if rule.auto_execute and rule.is_mock and account.is_mock
                           else "当前仅生成告警，不执行真实暂停或其他真实平台操作。")
                    ),
                ))
                alerts_created += 1

            # Execution is fail-closed: rule, plan and owning account must all be Mock.
            if rule.auto_execute and rule.is_mock and plan.is_mock and account.is_mock:
                if rule.action_type == "PAUSE":
                    previous_status = plan.status
                    plan.status = "PAUSED"
                    db.add(OperationLog(
                        account_id=account.id, plan_id=plan.plan_id, operation="AUTO_PAUSE",
                        result="SUCCESS",
                        detail={
                            "source": "MOCK_RULE_ENGINE", "rule_id": rule.id, "rule_name": rule.name,
                            "rule_version": rule.version, "reason": "ROI_THRESHOLD_MATCHED",
                            "stat_window": plan.stat_window, "spend": str(plan.spend), "roi": str(plan.roi),
                            "roi_operator": rule.roi_operator, "roi_threshold": str(rule.roi_threshold),
                            "previous_status": previous_status, "new_status": plan.status, "is_mock": True,
                        },
                    ))
                    plans_auto_paused += 1
                    execution_modes.add("MOCK_AUTO_PAUSE")
                elif rule.action_type == "REDUCE_BUDGET":
                    if plan.daily_budget is not None and plan.daily_budget > rule.min_daily_budget:
                        if not _budget_action_in_cooldown(db, account.id, plan.plan_id, rule):
                            previous_budget = Decimal(plan.daily_budget)
                            reduction_factor = Decimal("1") - (Decimal(rule.budget_decrease_percent) / Decimal("100"))
                            proposed_budget = (previous_budget * reduction_factor).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                            new_budget = max(Decimal(rule.min_daily_budget), proposed_budget)
                            if new_budget < previous_budget:
                                plan.daily_budget = new_budget
                                db.add(OperationLog(
                                    account_id=account.id, plan_id=plan.plan_id,
                                    operation="AUTO_BUDGET_DECREASE", result="SUCCESS",
                                    detail={
                                        "source": "MOCK_RULE_ENGINE", "rule_id": rule.id, "rule_name": rule.name,
                                        "rule_version": rule.version, "reason": "ROI_THRESHOLD_MATCHED",
                                        "stat_window": plan.stat_window, "spend": str(plan.spend), "roi": str(plan.roi),
                                        "roi_operator": rule.roi_operator, "roi_threshold": str(rule.roi_threshold),
                                        "previous_daily_budget": str(previous_budget), "new_daily_budget": str(new_budget),
                                        "decrease_percent": str(rule.budget_decrease_percent),
                                        "minimum_daily_budget": str(rule.min_daily_budget), "is_mock": True,
                                    },
                                ))
                                plans_budget_reduced += 1
                                execution_modes.add("MOCK_AUTO_BUDGET_DECREASE")
            # Rules are ordered by priority; only the highest-priority matching rule acts.
            break

    db.commit()
    mode = "+".join(sorted(execution_modes)) if execution_modes else "ALERT_ONLY"
    return {
        "plans_checked": checked,
        "alerts_created": alerts_created,
        "stale_data_skipped": stale_data_skipped,
        "plans_auto_paused": plans_auto_paused,
        "plans_budget_reduced": plans_budget_reduced,
        "execution_mode": mode,
    }
