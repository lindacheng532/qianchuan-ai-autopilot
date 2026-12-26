from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "qianchuan_autopilot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.monitoring", "app.tasks.snapshots", "app.tasks.mock_metrics"],
)

celery_app.conf.update(
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    beat_schedule={
        "check-due-monitor-rules-every-minute": {
            "task": "app.tasks.monitoring.run_due_rules",
            "schedule": 60.0,
        },
        "refresh-mock-plan-metrics-every-10-minutes": {
            "task": "app.tasks.mock_metrics.refresh_mock_plan_metrics",
            "schedule": crontab(minute="*/10"),
        },
        "capture-plan-metric-snapshots-every-30-minutes": {
            "task": "app.tasks.snapshots.capture_plan_metric_snapshots",
            "schedule": crontab(minute="*/30"),
        },
    },
)
