from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdPlan, AlertEvent, MonitorRule


def evaluate_enabled_rules(db: Session) -> dict:
    rules = db.scalars(
        select(MonitorRule).where(MonitorRule.enabled.is_(True)).order_by(MonitorRule.priority.asc())
    ).all()
    plans = db.scalars(select(AdPlan)).all()
    checked = 0
    alerts_created = 0
    skipped_stale = 0

    for plan in plans:
        for rule in rules:
            if plan.stat_window != rule.stat_window:
                continue
            checked += 1
            age_limit = datetime.utcnow() - timedelta(minutes=rule.data_max_age_minutes)
            if plan.data_updated_at < age_limit:
                skipped_stale += 1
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

            exists = db.scalar(
                select(AlertEvent.id).where(
                    AlertEvent.plan_id == plan.plan_id,
                    AlertEvent.rule_id == rule.id,
                    AlertEvent.status == "OPEN",
                ).limit(1)
            )
            if exists:
                continue
            account = plan.account
            db.add(AlertEvent(
                account_id=account.id,
                plan_id=plan.plan_id,
                rule_id=rule.id,
                level="WARNING",
                title=f"ROI 触发规则：{plan.plan_name}",
                message=f"统计周期：{plan.stat_window}；消耗：{plan.spend}；ROI：{plan.roi}；阈值：{rule.roi_operator} {rule.roi_threshold}。当前版本只生成告警，不执行真实暂停。",
            ))
            alerts_created += 1

    db.commit()
    return {"plans_checked": checked, "alerts_created": alerts_created, "stale_data_skipped": skipped_stale, "execution_mode": "ALERT_ONLY"}
