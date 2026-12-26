"""Historical analytics services."""

from app.services.analytics.metric_snapshots import collect_metric_snapshots

__all__ = ["collect_metric_snapshots"]
