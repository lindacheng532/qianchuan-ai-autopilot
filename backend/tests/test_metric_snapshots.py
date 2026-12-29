from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from app.api.analytics import get_metric_snapshots
from app.models import MetricSnapshot
from app.services.metric_snapshots import collect_metric_snapshots


def test_snapshot_collection_is_idempotent_per_30_minute_bucket(db_session, plan):
    now = utc_now()
    captured_at = now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)
    plan.data_updated_at = captured_at - timedelta(minutes=1)
    plan.impressions = 12000
    plan.clicks = 360
    plan.conversion_orders = 18
    first = collect_metric_snapshots(db_session, captured_at=captured_at)
    second = collect_metric_snapshots(db_session, captured_at=captured_at + timedelta(minutes=12))

    assert first == {
        "plans_seen": 1,
        "snapshots_created": 1,
        "duplicates_skipped": 0,
        "warnings": 0,
    }
    assert second["snapshots_created"] == 0
    assert second["duplicates_skipped"] == 1
    assert db_session.query(MetricSnapshot).count() == 1
    snapshot = db_session.query(MetricSnapshot).one()
    assert snapshot.impressions == 12000
    assert snapshot.clicks == 360
    assert snapshot.conversion_orders == 18


def test_snapshot_marks_stale_source_data(db_session, plan):
    captured_at = datetime(2026, 12, 26, 10, 0, 0)
    plan.data_updated_at = captured_at - timedelta(minutes=45)

    result = collect_metric_snapshots(db_session, captured_at=captured_at)

    snapshot = db_session.query(MetricSnapshot).one()
    assert result["warnings"] == 1
    assert snapshot.quality_status == "WARNING"
    assert "STALE" in snapshot.quality_flags
    assert snapshot.source_updated_at == plan.data_updated_at


def test_snapshot_marks_counter_reset_without_negative_delta(db_session, plan):
    first_time = datetime(2026, 12, 26, 10, 0, 0)
    plan.spend = Decimal("500.00")
    plan.revenue = Decimal("900.00")
    plan.data_updated_at = first_time - timedelta(minutes=1)
    collect_metric_snapshots(db_session, captured_at=first_time)

    second_time = datetime(2026, 12, 26, 10, 30, 0)
    plan.spend = Decimal("12.00")
    plan.revenue = Decimal("20.00")
    plan.data_updated_at = second_time - timedelta(minutes=1)
    result = collect_metric_snapshots(db_session, captured_at=second_time)

    snapshots = db_session.query(MetricSnapshot).order_by(MetricSnapshot.captured_at.asc()).all()
    assert result["snapshots_created"] == 1
    assert snapshots[1].quality_status == "WARNING"
    assert "COUNTER_RESET" in snapshots[1].quality_flags
    assert snapshots[1].spend == Decimal("12.00")


def test_snapshot_marks_stat_window_and_source_time_regression(db_session, plan):
    first_time = datetime(2026, 12, 26, 10, 0, 0)
    plan.data_updated_at = first_time - timedelta(minutes=1)
    collect_metric_snapshots(db_session, captured_at=first_time)

    second_time = datetime(2026, 12, 26, 10, 30, 0)
    plan.stat_window = "YESTERDAY"
    plan.data_updated_at = first_time - timedelta(minutes=2)
    collect_metric_snapshots(db_session, captured_at=second_time)

    latest = db_session.query(MetricSnapshot).order_by(MetricSnapshot.captured_at.desc()).first()
    assert "STAT_WINDOW_CHANGED" in latest.quality_flags
    assert "SOURCE_TIME_REGRESSED" in latest.quality_flags


def test_snapshot_query_filters_account_plan_and_time(db_session, account, plan):
    captured_at = utc_now().replace(second=0, microsecond=0)
    plan.data_updated_at = captured_at - timedelta(minutes=1)
    plan.impressions = 10000
    plan.clicks = 250
    plan.conversion_orders = 10
    collect_metric_snapshots(db_session, captured_at=captured_at)

    result = get_metric_snapshots(
        account_id=account.id,
        ad_plan_id=plan.id,
        plan_id=plan.plan_id,
        start_at=captured_at - timedelta(minutes=1),
        end_at=captured_at + timedelta(minutes=1),
        db=db_session,
    )

    assert result["total"] == 1
    assert result["read_only"] is True
    assert result["metric_semantics"] == "RAW_CUMULATIVE_OBSERVATIONS"
    assert result["items"][0]["plan_id"] == plan.plan_id
    assert result["items"][0]["quality_status"] == "OK"
    assert result["items"][0]["impressions"] == 10000
    assert result["items"][0]["clicks"] == 250
    assert result["items"][0]["conversion_orders"] == 10
    assert result["items"][0]["ctr"] == Decimal("0.0250")
    assert result["items"][0]["cpm"] == Decimal("20.00")


def test_snapshot_query_returns_empty_result_for_unmatched_plan(db_session):
    result = get_metric_snapshots(plan_id="NOT-FOUND", db=db_session)
    assert result["items"] == []
    assert result["total"] == 0



def test_snapshot_marks_funnel_counter_reset(db_session, plan):
    first_time = datetime(2026, 12, 26, 10, 0, 0)
    plan.impressions = 5000
    plan.clicks = 150
    plan.conversion_orders = 8
    plan.data_updated_at = first_time - timedelta(minutes=1)
    collect_metric_snapshots(db_session, captured_at=first_time)

    second_time = datetime(2026, 12, 26, 10, 30, 0)
    plan.impressions = 100
    plan.clicks = 3
    plan.conversion_orders = 0
    plan.data_updated_at = second_time - timedelta(minutes=1)
    collect_metric_snapshots(db_session, captured_at=second_time)

    latest = db_session.query(MetricSnapshot).order_by(MetricSnapshot.captured_at.desc()).first()
    assert latest.quality_status == "WARNING"
    assert "COUNTER_RESET" in latest.quality_flags
