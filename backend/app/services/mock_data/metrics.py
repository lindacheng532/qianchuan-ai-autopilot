from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdPlan

MOCK_METRIC_REFRESH_INTERVAL_MINUTES = 10
SPEND_INCREMENT = Decimal("1.00")
REVENUE_INCREMENT = Decimal("1.50")
ROI_QUANTUM = Decimal("0.0001")
CHINA_TIMEZONE = ZoneInfo("Asia/Shanghai")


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
    conversion_rate = Decimal(30 + seed % 31) / Decimal("1000")

    impressions = int((spend * impressions_per_yuan).to_integral_value(rounding=ROUND_HALF_UP))
    clicks = int((Decimal(impressions) * ctr).to_integral_value(rounding=ROUND_HALF_UP))
    orders = int((Decimal(clicks) * conversion_rate).to_integral_value(rounding=ROUND_HALF_UP))
    clicks = max(clicks, orders)
    impressions = max(impressions, clicks)

    plan.impressions = impressions
    plan.clicks = clicks
    plan.conversion_orders = orders


def apply_mock_funnel_increment(plan: AdPlan, spend_increment: Decimal, refreshed_at: datetime) -> None:
    """Add time-of-day weighted traffic to a Mock plan's cumulative counters."""
    if spend_increment <= 0:
        return
    seed = sum(ord(char) for char in plan.plan_id)
    impressions_per_yuan = 110 + seed % 51
    ctr = Decimal(20 + seed % 20) / Decimal("1000")
    conversion_rate = Decimal(30 + seed % 31) / Decimal("1000")

    if refreshed_at.tzinfo is None:
        hour = refreshed_at.replace(tzinfo=timezone.utc).astimezone(CHINA_TIMEZONE).hour
    else:
        hour = refreshed_at.astimezone(CHINA_TIMEZONE).hour
    if 0 <= hour < 6:
        time_factor = Decimal("0.60")
    elif 6 <= hour < 10:
        time_factor = Decimal("0.85")
    elif 10 <= hour < 14:
        time_factor = Decimal("1.20")
    elif 14 <= hour < 18:
        time_factor = Decimal("1.00")
    elif 18 <= hour < 22:
        time_factor = Decimal("1.30")
    else:
        time_factor = Decimal("0.75")

    added_impressions = int(
        (spend_increment * impressions_per_yuan * time_factor).to_integral_value(rounding=ROUND_HALF_UP)
    )
    added_clicks = int((Decimal(added_impressions) * ctr).to_integral_value(rounding=ROUND_HALF_UP))
    plan.impressions = int(plan.impressions or 0) + added_impressions
    plan.clicks = int(plan.clicks or 0) + added_clicks
    plan.conversion_orders = max(
        int(plan.conversion_orders or 0),
        int((Decimal(plan.clicks) * conversion_rate).to_integral_value(rounding=ROUND_HALF_UP)),
    )
    plan.clicks = max(plan.clicks, plan.conversion_orders)
    plan.impressions = max(plan.impressions, plan.clicks)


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

        current_spend = Decimal(plan.spend or 0)
        if (
            current_spend > 0
            and int(plan.impressions or 0) == 0
            and int(plan.clicks or 0) == 0
            and int(plan.conversion_orders or 0) == 0
        ):
            apply_mock_funnel_metrics(plan)

        if plan.status == "RUNNING":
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
                apply_mock_funnel_increment(plan, spend_increment, now)
                totals["running_plans_advanced"] += 1

        # Paused Mock plans still receive a fresh source timestamp, but their
        # cumulative delivery metrics remain unchanged apart from initial backfill.
        plan.data_updated_at = now
        totals["plans_refreshed"] += 1

    db.commit()
    return totals
