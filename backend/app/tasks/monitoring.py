from datetime import datetime, timedelta

import redis
from celery.utils.log import get_task_logger
from sqlalchemy import or_, select

from app.celery_app import celery_app
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import MonitorRule
from app.services.rule_engine import evaluate_enabled_rules

logger = get_task_logger(__name__)


@celery_app.task(name="app.tasks.monitoring.run_due_rules")
def run_due_rules() -> dict:
    """Run each enabled rule when its own interval is due; alerts only, never platform actions."""
    now = datetime.utcnow()
    redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    db = SessionLocal()
    totals = {"rules_due": 0, "rules_run": 0, "plans_checked": 0, "alerts_created": 0, "locks_skipped": 0}

    try:
        rules = db.scalars(
            select(MonitorRule).where(
                MonitorRule.enabled.is_(True),
                or_(
                    MonitorRule.last_checked_at.is_(None),
                    MonitorRule.last_checked_at <= now - timedelta(seconds=MonitorRule.interval_minutes * 60),
                ),
            ).order_by(MonitorRule.priority.asc(), MonitorRule.id.asc())
        ).all()
        totals["rules_due"] = len(rules)

        for candidate in rules:
            lock_key = f"qianchuan:monitor:rule:{candidate.id}"
            lock = redis_client.lock(lock_key, timeout=max(candidate.interval_minutes * 60, 120), blocking=False)
            acquired = lock.acquire(blocking=False)
            if not acquired:
                totals["locks_skipped"] += 1
                continue

            try:
                rule = db.get(MonitorRule, candidate.id)
                if rule is None or not rule.enabled:
                    continue
                # Re-check due status after acquiring the distributed lock.
                if rule.last_checked_at and rule.last_checked_at > datetime.utcnow() - timedelta(minutes=rule.interval_minutes):
                    continue

                result = evaluate_enabled_rules(db, rule_ids=[rule.id])
                totals["rules_run"] += 1
                totals["plans_checked"] += result["plans_checked"]
                totals["alerts_created"] += result["alerts_created"]
                rule.last_checked_at = datetime.utcnow()
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("Monitor rule %s failed", candidate.id)
            finally:
                try:
                    lock.release()
                except redis.exceptions.LockError:
                    logger.warning("Lock expired before release for rule %s", candidate.id)
    finally:
        db.close()
        redis_client.close()

    return totals
