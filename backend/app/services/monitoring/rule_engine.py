from datetime import datetime, timedelta
from app.core.time import utc_now

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import AdPlan, AlertEvent, MonitorRule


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
            return {"plans_checked": 0, "alerts_created": 0, "stale_data_skipped": 0, "execution_mode": "ALERT_ONLY"}
        rule_query = rule_query.where(MonitorRule.id.in_(rule_ids))
    rules = db.scalars(rule_query.order_by(MonitorRule.priority.asc())).all()
    plans = db.scalars(select(AdPlan)).all()
    checked = 0
    alerts_created = 0
    stale_data_skipped = 0

    for plan in plans:
        for rule in rules:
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
            if _alert_exists(db, account.id, plan.plan_id, rule.id, title, rule.cooldown_minutes):
                # A higher-priority matching rule already owns this plan's alert decision.
                break

            db.add(AlertEvent(
                account_id=account.id,
                plan_id=plan.plan_id,
                rule_id=rule.id,
                level="WARNING",
                title=title,
                message=f"统计周期：{plan.stat_window}；消耗：{plan.spend}；ROI：{plan.roi}；阈值：{rule.roi_operator} {rule.roi_threshold}。当前版本只生成告警，不执行真实暂停。",
            ))
            alerts_created += 1
            # Rules are ordered by priority; only the highest-priority matching rule alerts.
            break

    db.commit()
    return {
        "plans_checked": checked,
        "alerts_created": alerts_created,
        "stale_data_skipped": stale_data_skipped,
        "execution_mode": "ALERT_ONLY",
    }
