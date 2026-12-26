from celery.utils.log import get_task_logger

from app.celery_app import celery_app
from app.db.session import SessionLocal
from app.services.analytics.metric_snapshots import collect_metric_snapshots

logger = get_task_logger(__name__)


@celery_app.task(name="app.tasks.snapshots.capture_plan_metric_snapshots")
def capture_plan_metric_snapshots() -> dict:
    """Collect read-only plan metric observations; this task never calls platform APIs."""
    db = SessionLocal()
    try:
        result = collect_metric_snapshots(db)
        logger.info("Metric snapshot collection finished: %s", result)
        return result
    except Exception:
        db.rollback()
        logger.exception("Metric snapshot collection failed")
        raise
    finally:
        db.close()
