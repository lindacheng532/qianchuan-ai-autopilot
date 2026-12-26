from celery.utils.log import get_task_logger

from app.celery_app import celery_app
from app.db.session import SessionLocal
from app.services.mock_data.metrics import refresh_mock_plan_metrics

logger = get_task_logger(__name__)


@celery_app.task(name="app.tasks.mock_metrics.refresh_mock_plan_metrics")
def refresh_mock_plan_metrics_task() -> dict:
    """Refresh local Mock plan observations; never calls or changes the ad platform."""
    db = SessionLocal()
    try:
        result = refresh_mock_plan_metrics(db)
        logger.info("Mock metric refresh finished: %s", result)
        return result
    except Exception:
        db.rollback()
        logger.exception("Mock metric refresh failed")
        raise
    finally:
        db.close()
