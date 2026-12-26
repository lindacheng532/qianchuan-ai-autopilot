"""Backward-compatible import for analytics snapshot collection."""

from app.services.analytics.metric_snapshots import (
    DEFAULT_STALE_MINUTES,
    SNAPSHOT_INTERVAL_MINUTES,
    collect_metric_snapshots,
)

__all__ = ["DEFAULT_STALE_MINUTES", "SNAPSHOT_INTERVAL_MINUTES", "collect_metric_snapshots"]
