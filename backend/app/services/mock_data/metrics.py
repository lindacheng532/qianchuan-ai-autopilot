from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdPlan

MOCK_METRIC_REFRESH_INTERVAL_MINUTES = 10
SPEND_INCREMENT = Decimal("1.00")
REVENUE_INCREMENT = Decimal("1.50")
ROI_QUANTUM = Decimal("0.0001")


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def refresh_mock_plan_metrics(
    db: Session,
    refreshed_at: datetime | None = None,
) -> dict:
    """Advance local Mock observations without touching non-Mock plans or platform APIs.

    Repeated task deliveries inside the refresh interval are idempotent because the
    plan's source timestamp is used as the per-plan refresh checkpoint.
    """
    now = _utc_naive(refreshed_at or datetime.now(timezone.utc))
    cutoff = now - timedelta(minutes=MOCK_METRIC_REFRESH_INTERVAL_MINUTES)
    totals = {
        "mock_plans_seen": 0,
        "plans_refreshed": 0,
        "running_plans_advanced": 0,
        "recent_plans_skipped": 0,
    }

    plans = db.scalars(
        select(AdPlan)
        .where(AdPlan.is_mock.is_(True))
        .order_by(AdPlan.id.asc())
    ).all()

    for plan in plans:
        totals["mock_plans_seen"] += 1
        source_updated_at = _utc_naive(plan.data_updated_at) if plan.data_updated_at else None
        if source_updated_at is not None and source_updated_at > cutoff:
            totals["recent_plans_skipped"] += 1
            continue

        if plan.status == "RUNNING":
            plan.spend = Decimal(plan.spend or 0) + SPEND_INCREMENT
            plan.revenue = Decimal(plan.revenue or 0) + REVENUE_INCREMENT
            spend = Decimal(plan.spend)
            revenue = Decimal(plan.revenue)
            plan.roi = (revenue / spend).quantize(ROI_QUANTUM) if spend > 0 else Decimal("0")
            totals["running_plans_advanced"] += 1

        # Paused Mock plans still receive a fresh source timestamp, but their
        # cumulative delivery metrics remain unchanged.
        plan.data_updated_at = now
        totals["plans_refreshed"] += 1

    db.commit()
    return totals
