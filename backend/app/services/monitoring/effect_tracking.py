from datetime import datetime
from decimal import Decimal

from app.core.time import utc_now
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdPlan, OperationLog


TRACKED_OPERATIONS = ("AUTO_PAUSE", "AUTO_BUDGET_DECREASE")
METRIC_FIELDS = ("spend", "revenue", "roi", "impressions", "clicks", "conversion_orders")


def _snapshot(plan: AdPlan) -> dict:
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


def _delta(before, after, field):
    if before is None or after is None:
        return None
    if field in ("impressions", "clicks", "conversion_orders"):
        return int(after) - int(before)
    return str(Decimal(str(after)) - Decimal(str(before)))


def finalize_due_optimization_effects(db: Session, now: datetime | None = None) -> dict:
    """Complete 60-minute before/after observations for successful Mock optimizations."""
    current_time = now or utc_now()
    logs = db.scalars(
        select(OperationLog).where(
            OperationLog.operation.in_(TRACKED_OPERATIONS),
            OperationLog.result == "SUCCESS",
            OperationLog.detail["is_mock"].as_boolean().is_(True),
            OperationLog.detail["effect_tracking"]["status"].as_string() == "PENDING",
        ).order_by(OperationLog.id.asc())
    ).all()
    completed = skipped = 0

    for log in logs:
        detail = dict(log.detail or {})
        tracking = dict(detail.get("effect_tracking") or {})
        if tracking.get("status") != "PENDING":
            continue
        if not detail.get("is_mock") or not tracking.get("observe_after"):
            continue

        observe_after = datetime.fromisoformat(tracking["observe_after"])
        if observe_after > current_time:
            continue

        plan = db.scalar(
            select(AdPlan).where(
                AdPlan.account_id == log.account_id,
                AdPlan.plan_id == log.plan_id,
                AdPlan.is_mock.is_(True),
            )
        )
        if plan is None:
            tracking["status"] = "PLAN_NOT_FOUND"
            tracking["completed_at"] = current_time.isoformat()
            detail["effect_tracking"] = tracking
            log.detail = detail
            skipped += 1
            continue

        before = tracking.get("before") or {}
        after = _snapshot(plan)
        deltas = {field: _delta(before.get(field), after.get(field), field) for field in METRIC_FIELDS}
        deltas["daily_budget"] = _delta(before.get("daily_budget"), after.get("daily_budget"), "daily_budget")
        tracking.update({
            "status": "COMPLETED",
            "completed_at": current_time.isoformat(),
            "after": after,
            "delta": deltas,
            "observation_minutes": 60,
        })
        detail["effect_tracking"] = tracking
        log.detail = detail
        completed += 1

    if completed or skipped:
        db.commit()
    return {"effects_completed": completed, "effects_plan_missing": skipped}
