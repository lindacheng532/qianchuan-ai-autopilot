from datetime import timedelta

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


def evaluate_enabled_rules(db: Session, rule_ids: list[int] | None = None) -> dict:
    rule_query = select(MonitorRule).where(MonitorRule.enabled.is_(True))
    if rule_ids is not None:
        if not rule_ids:
            return {
                "plans_checked": 0, "alerts_created": 0, "stale_data_skipped": 0,
                "plans_auto_paused": 0, "execution_mode": "ALERT_ONLY",
            }
        rule_query = rule_query.where(MonitorRule.id.in_(rule_ids))
    rules = db.scalars(rule_query.order_by(MonitorRule.priority.asc())).all()
    plans = db.scalars(select(AdPlan).where(AdPlan.status == "RUNNING")).all()
    checked = alerts_created = stale_data_skipped = plans_auto_paused = 0
    auto_pause_used = False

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
                        account_id=account.id,
                        plan_id=plan.plan_id,
                        rule_id=rule.id,
                        level="WARNING",
                        title=title,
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
            alert_exists = _alert_exists(db, account.id, plan.plan_id, rule.id, title, rule.cooldown_minutes)
            if not alert_exists:
                db.add(AlertEvent(
                    account_id=account.id,
                    plan_id=plan.plan_id,
                    rule_id=rule.id,
                    level="WARNING",
                    title=title,
                    message=(
                        f"统计周期：{plan.stat_window}；消耗：{plan.spend}；ROI：{plan.roi}；"
                        f"阈值：{rule.roi_operator} {rule.roi_threshold}。"
                        + ("自动暂停了该 Mock 计划。" if rule.auto_execute and rule.is_mock and account.is_mock
                           else "当前仅生成告警，不执行真实暂停或其他计划操作。")
                    ),
                ))
                alerts_created += 1

            # Only a Mock rule may execute, and both the plan and owning account must be Mock.
            if rule.auto_execute and rule.is_mock and plan.is_mock and account.is_mock and rule.action_type == "PAUSE":
                previous_status = plan.status
                plan.status = "PAUSED"
                db.add(OperationLog(
                    account_id=account.id,
                    plan_id=plan.plan_id,
                    operation="AUTO_PAUSE",
                    result="SUCCESS",
                    detail={
                        "source": "MOCK_RULE_ENGINE",
                        "rule_id": rule.id,
                        "rule_name": rule.name,
                        "rule_version": rule.version,
                        "reason": "ROI_THRESHOLD_MATCHED",
                        "stat_window": plan.stat_window,
                        "spend": str(plan.spend),
                        "roi": str(plan.roi),
                        "roi_operator": rule.roi_operator,
                        "roi_threshold": str(rule.roi_threshold),
                        "previous_status": previous_status,
                        "new_status": plan.status,
                        "is_mock": True,
                    },
                ))
                plans_auto_paused += 1
                auto_pause_used = True

            # Rules are ordered by priority; only the highest-priority matching rule acts.
            break

    db.commit()
    return {
        "plans_checked": checked,
        "alerts_created": alerts_created,
        "stale_data_skipped": stale_data_skipped,
        "plans_auto_paused": plans_auto_paused,
        "execution_mode": "MOCK_AUTO_PAUSE" if auto_pause_used else "ALERT_ONLY",
    }
