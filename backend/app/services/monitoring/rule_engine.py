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


def _budget_action_in_cooldown(db: Session, account_id: int, plan_id: str, cooldown_minutes: int) -> bool:
    """Apply budget cooldown per plan, not per rule, to prevent stacked reductions."""
    if cooldown_minutes <= 0:
        return False
    cutoff = utc_now() - timedelta(minutes=cooldown_minutes)
    return db.scalar(
        select(OperationLog.id).where(
            OperationLog.account_id == account_id,
            OperationLog.plan_id == plan_id,
            OperationLog.operation == "AUTO_BUDGET_DECREASE",
            OperationLog.result == "SUCCESS",
            OperationLog.created_at >= cutoff,
        ).limit(1).with_for_update()
    ) is not None


def _metric_context(plan: AdPlan) -> dict:
    return {
        "stat_window": plan.stat_window,
        "spend": str(plan.spend),
        "revenue": str(plan.revenue),
        "roi": str(plan.roi),
        "impressions": int(plan.impressions or 0),
        "clicks": int(plan.clicks or 0),
        "conversion_orders": int(plan.conversion_orders or 0),
    }


def _effect_snapshot(plan: AdPlan) -> dict:
    return {
        "status": plan.status,
        "daily_budget": str(plan.daily_budget) if plan.daily_budget is not None else None,
        "spend": str(plan.spend),
        "revenue": str(plan.revenue),
        "roi": str(plan.roi),
        "impressions": int(plan.impressions or 0),
        "clicks": int(plan.clicks or 0),
        "conversion_orders": int(plan.conversion_orders or 0),
    }


def _effect_tracking(before: dict, after_action: dict) -> dict:
    return {
        "status": "PENDING",
        "observation_minutes": 60,
        "observe_after": (utc_now() + timedelta(minutes=60)).isoformat(),
        "before": before,
        "after_action": after_action,
    }


def _execute_mock_action(db: Session, plan: AdPlan, account, rule: MonitorRule) -> tuple[str, str]:
    """Execute one fail-closed Mock action and return an accurate outcome/message."""
    if not (rule.auto_execute and rule.is_mock and plan.is_mock and account.is_mock):
        if rule.auto_execute:
            return "BLOCKED_SOURCE", "自动执行被安全保护拦截：规则、计划和账户必须全部属于 Mock。"
        return "ALERT_ONLY", "当前仅生成告警，不执行真实暂停或其他真实平台操作；自动执行未开启。"

    metrics = _metric_context(plan)
    if rule.action_type == "PAUSE":
        before_effect = _effect_snapshot(plan)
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
                **metrics,
                "roi_operator": rule.roi_operator,
                "roi_threshold": str(rule.roi_threshold),
                "previous_status": previous_status,
                "new_status": plan.status,
                "is_mock": True,
                "effect_tracking": _effect_tracking(before_effect, _effect_snapshot(plan)),
            },
        ))
        return "SUCCESS", "已执行 Mock 自动暂停。"

    if rule.action_type == "REDUCE_BUDGET":
        if plan.daily_budget is None:
            return "SKIPPED_NO_BUDGET", "触发条件已满足，但计划未设置每日预算，未执行降预算。"
        previous_budget = Decimal(plan.daily_budget)
        minimum_budget = Decimal(rule.min_daily_budget)
        if previous_budget <= minimum_budget:
            return "SKIPPED_MINIMUM_BUDGET", f"触发条件已满足，但每日预算已达到最低值 ¥{minimum_budget}，未继续降低。"
        if _budget_action_in_cooldown(db, account.id, plan.plan_id, rule.cooldown_minutes):
            return "SKIPPED_COOLDOWN", f"触发条件已满足，但该计划仍在预算调整冷却期（{rule.cooldown_minutes} 分钟），本次未重复调整。"

        reduction_factor = Decimal("1") - (Decimal(rule.budget_decrease_percent) / Decimal("100"))
        proposed_budget = (previous_budget * reduction_factor).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        new_budget = max(minimum_budget, proposed_budget)
        if new_budget >= previous_budget:
            return "SKIPPED_NO_CHANGE", "触发条件已满足，但计算后的预算没有下降，本次未执行调整。"

        before_effect = _effect_snapshot(plan)
        plan.daily_budget = new_budget
        db.add(OperationLog(
            account_id=account.id,
            plan_id=plan.plan_id,
            operation="AUTO_BUDGET_DECREASE",
            result="SUCCESS",
            detail={
                "source": "MOCK_RULE_ENGINE",
                "rule_id": rule.id,
                "rule_name": rule.name,
                "rule_version": rule.version,
                "reason": "ROI_THRESHOLD_MATCHED",
                **metrics,
                "roi_operator": rule.roi_operator,
                "roi_threshold": str(rule.roi_threshold),
                "previous_daily_budget": str(previous_budget),
                "new_daily_budget": str(new_budget),
                "decrease_percent": str(rule.budget_decrease_percent),
                "minimum_daily_budget": str(minimum_budget),
                "is_mock": True,
                "effect_tracking": _effect_tracking(before_effect, _effect_snapshot(plan)),
            },
        ))
        return "SUCCESS", f"已执行 Mock 自动降预算：¥{previous_budget} → ¥{new_budget}。"

    return "SKIPPED_UNSUPPORTED_ACTION", f"当前动作类型 {rule.action_type} 不受支持，未执行自动操作。"


def evaluate_enabled_rules(db: Session, rule_ids: list[int] | None = None) -> dict:
    rule_query = select(MonitorRule).where(MonitorRule.enabled.is_(True))
    if rule_ids is not None:
        if not rule_ids:
            return {
                "plans_checked": 0, "alerts_created": 0, "stale_data_skipped": 0,
                "plans_auto_paused": 0, "plans_budget_reduced": 0,
                "plans_auto_action_skipped": 0, "plans_auto_action_blocked": 0,
                "execution_mode": "ALERT_ONLY",
            }
        rule_query = rule_query.where(MonitorRule.id.in_(rule_ids))
    rules = db.scalars(rule_query.order_by(MonitorRule.priority.asc(), MonitorRule.id.asc())).all()
    # Serialize rule evaluations on the affected plan rows. This prevents two
    # independently locked rule tasks from changing one plan concurrently.
    plans = db.scalars(
        select(AdPlan)
        .where(AdPlan.status == "RUNNING")
        .order_by(AdPlan.id.asc())
        .with_for_update()
    ).all()
    checked = alerts_created = stale_data_skipped = 0
    plans_auto_paused = plans_budget_reduced = plans_auto_action_skipped = plans_auto_action_blocked = 0
    execution_modes: set[str] = set()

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

            action_status, action_message = _execute_mock_action(db, plan, account, rule)
            if action_status == "SUCCESS":
                if rule.action_type == "PAUSE":
                    plans_auto_paused += 1
                    execution_modes.add("MOCK_AUTO_PAUSE")
                elif rule.action_type == "REDUCE_BUDGET":
                    plans_budget_reduced += 1
                    execution_modes.add("MOCK_AUTO_BUDGET_DECREASE")
            elif action_status.startswith("SKIPPED_"):
                plans_auto_action_skipped += 1
            elif action_status == "BLOCKED_SOURCE":
                plans_auto_action_blocked += 1

            title = f"ROI 触发规则：{plan.plan_name}"
            if not _alert_exists(db, account.id, plan.plan_id, rule.id, title, rule.cooldown_minutes):
                db.add(AlertEvent(
                    account_id=account.id,
                    plan_id=plan.plan_id,
                    rule_id=rule.id,
                    level="WARNING",
                    title=title,
                    message=(
                        f"统计周期：{plan.stat_window}；消耗：{plan.spend}；ROI：{plan.roi}；"
                        f"阈值：{rule.roi_operator} {rule.roi_threshold}。{action_message}"
                    ),
                ))
                alerts_created += 1

            # One highest-priority matching rule is allowed to decide each plan per evaluation.
            break

    db.commit()
    mode = "+".join(sorted(execution_modes)) if execution_modes else "ALERT_ONLY"
    return {
        "plans_checked": checked,
        "alerts_created": alerts_created,
        "stale_data_skipped": stale_data_skipped,
        "plans_auto_paused": plans_auto_paused,
        "plans_budget_reduced": plans_budget_reduced,
        "plans_auto_action_skipped": plans_auto_action_skipped,
        "plans_auto_action_blocked": plans_auto_action_blocked,
        "execution_mode": mode,
    }
