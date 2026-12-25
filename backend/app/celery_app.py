from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "qianchuan_autopilot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.monitoring"],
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
        }
    },
)
