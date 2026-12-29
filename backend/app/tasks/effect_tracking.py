from celery.utils.log import get_task_logger

from app.celery_app import celery_app
from app.db.session import SessionLocal
from app.services.monitoring.effect_tracking import finalize_due_optimization_effects

logger = get_task_logger(__name__)


@celery_app.task(name="app.tasks.effect_tracking.finalize_optimization_effects")
def finalize_optimization_effects() -> dict:
    """Complete delayed before/after observations for Mock optimization actions."""
    db = SessionLocal()
    try:
        result = finalize_due_optimization_effects(db)
        logger.info("Optimization effect tracking finished: %s", result)
        return result
    except Exception:
        db.rollback()
        logger.exception("Optimization effect tracking failed")
        raise
    finally:
        db.close()
