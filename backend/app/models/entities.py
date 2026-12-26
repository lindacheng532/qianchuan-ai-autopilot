"""Compatibility re-exports for the domain model package.

New code should import models from their domain modules or from app.models.
This module remains available for existing imports and Alembic metadata setup.
"""

from app.models.accounts import AdvertiserAccount
from app.models.alerts import AlertEvent
from app.models.metric_snapshots import MetricSnapshot
from app.models.operation_logs import OperationLog
from app.models.plans import AdPlan
from app.models.rules import MonitorRule

__all__ = [
    "AdvertiserAccount",
    "AdPlan",
    "MetricSnapshot",
    "MonitorRule",
    "AlertEvent",
    "OperationLog",
]
