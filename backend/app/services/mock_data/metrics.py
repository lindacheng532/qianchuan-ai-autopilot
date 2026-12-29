from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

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


def apply_mock_funnel_metrics(plan: AdPlan) -> None:
    """Derive stable cumulative funnel counters from Mock spend.

    The rates are sandbox assumptions, not claims about Qianchuan benchmarks.
    A stable plan-id seed gives products/plans visibly different but repeatable
    traffic profiles across refreshes and worker restarts.
    """
    spend = max(Decimal("0"), Decimal(plan.spend or 0))
    seed = sum(ord(char) for char in plan.plan_id)
    impressions_per_yuan = 110 + seed % 51
    ctr = Decimal(20 + seed % 20) / Decimal("1000")
    order_cost = Decimal(8 + seed % 5)

    impressions = int((spend * impressions_per_yuan).to_integral_value(rounding=ROUND_HALF_UP))
    clicks = int((Decimal(impressions) * ctr).to_integral_value(rounding=ROUND_HALF_UP))
    orders = int(spend // order_cost)
    clicks = max(clicks, orders)
    impressions = max(impressions, clicks)

    plan.impressions = impressions
    plan.clicks = clicks
    plan.conversion_orders = orders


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
        "budget_limited_plans": 0,
        "budget_exhausted_plans": 0,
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
            current_spend = Decimal(plan.spend or 0)
            spend_increment = SPEND_INCREMENT
            if plan.daily_budget is not None:
                remaining_budget = max(Decimal("0"), Decimal(plan.daily_budget) - current_spend)
                spend_increment = min(SPEND_INCREMENT, remaining_budget)
                if spend_increment < SPEND_INCREMENT:
                    totals["budget_limited_plans"] += 1
                if spend_increment == 0:
                    totals["budget_exhausted_plans"] += 1
            if spend_increment > 0:
                revenue_increment = (spend_increment * REVENUE_INCREMENT).quantize(Decimal("0.01"))
                plan.spend = current_spend + spend_increment
                plan.revenue = Decimal(plan.revenue or 0) + revenue_increment
                spend = Decimal(plan.spend)
                revenue = Decimal(plan.revenue)
                plan.roi = (revenue / spend).quantize(ROI_QUANTUM) if spend > 0 else Decimal("0")
                totals["running_plans_advanced"] += 1

        apply_mock_funnel_metrics(plan)
        # Paused Mock plans still receive a fresh source timestamp, but their
        # cumulative delivery metrics remain unchanged apart from initial backfill.
        plan.data_updated_at = now
        totals["plans_refreshed"] += 1

    db.commit()
    return totals
