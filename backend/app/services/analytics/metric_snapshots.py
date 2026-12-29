from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AdPlan, MetricSnapshot

SNAPSHOT_INTERVAL_MINUTES = 30
DEFAULT_STALE_MINUTES = 30


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _capture_bucket(value: datetime) -> datetime:
    value = _utc_naive(value)
    minute = 0 if value.minute < 30 else 30
    return value.replace(minute=minute, second=0, microsecond=0)


def collect_metric_snapshots(
    db: Session,
    captured_at: datetime | None = None,
    stale_minutes: int = DEFAULT_STALE_MINUTES,
) -> dict:
    """Persist raw cumulative observations once per plan and 30-minute UTC bucket."""
    now = _utc_naive(captured_at or datetime.now(timezone.utc))
    bucket = _capture_bucket(now)
    totals = {"plans_seen": 0, "snapshots_created": 0, "duplicates_skipped": 0, "warnings": 0}

    plans = db.scalars(select(AdPlan).order_by(AdPlan.id.asc())).all()
    for plan in plans:
        totals["plans_seen"] += 1
        exists = db.scalar(
            select(MetricSnapshot.id).where(
                MetricSnapshot.ad_plan_id == plan.id,
                MetricSnapshot.capture_bucket == bucket,
            ).limit(1)
        )
        if exists is not None:
            totals["duplicates_skipped"] += 1
            continue

        source_updated_at = _utc_naive(plan.data_updated_at) if plan.data_updated_at else None
        flags: list[str] = []
        if source_updated_at is None:
            flags.append("SOURCE_TIME_MISSING")
        else:
            if source_updated_at > now + timedelta(minutes=5):
                flags.append("SOURCE_TIME_IN_FUTURE")
            if now - source_updated_at > timedelta(minutes=stale_minutes):
                flags.append("STALE")

        previous = db.scalar(
            select(MetricSnapshot)
            .where(MetricSnapshot.ad_plan_id == plan.id)
            .order_by(MetricSnapshot.capture_bucket.desc(), MetricSnapshot.id.desc())
            .limit(1)
        )
        spend = Decimal(plan.spend or 0)
        revenue = Decimal(plan.revenue or 0)
        impressions = int(plan.impressions or 0)
        clicks = int(plan.clicks or 0)
        conversion_orders = int(plan.conversion_orders or 0)
        if previous is not None:
            if previous.stat_window != plan.stat_window:
                flags.append("STAT_WINDOW_CHANGED")
            if previous.stat_window == plan.stat_window and (
                spend < Decimal(previous.spend or 0)
                or revenue < Decimal(previous.revenue or 0)
                or impressions < int(previous.impressions or 0)
                or clicks < int(previous.clicks or 0)
                or conversion_orders < int(previous.conversion_orders or 0)
            ):
                flags.append("COUNTER_RESET")
            if (
                source_updated_at is not None
                and previous.source_updated_at is not None
                and source_updated_at < previous.source_updated_at
            ):
                flags.append("SOURCE_TIME_REGRESSED")

        snapshot = MetricSnapshot(
            account_id=plan.account_id,
            ad_plan_id=plan.id,
            plan_id=plan.plan_id,
            stat_window=plan.stat_window,
            spend=spend,
            revenue=revenue,
            roi=Decimal(plan.roi or 0),
            impressions=impressions,
            clicks=clicks,
            conversion_orders=conversion_orders,
            source_updated_at=source_updated_at,
            captured_at=now,
            capture_bucket=bucket,
            quality_status="WARNING" if flags else "OK",
            quality_flags=flags,
            is_mock=plan.is_mock,
        )
        try:
            with db.begin_nested():
                db.add(snapshot)
                db.flush()
        except IntegrityError:
            # The unique plan/bucket constraint is the final guard against concurrent retries.
            totals["duplicates_skipped"] += 1
            continue

        totals["snapshots_created"] += 1
        if flags:
            totals["warnings"] += 1

    db.commit()
    return totals
