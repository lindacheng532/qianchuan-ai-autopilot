from datetime import datetime, timedelta
from app.core.time import utc_now

import redis
from celery.utils.log import get_task_logger
from sqlalchemy import select

from app.celery_app import celery_app
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import MonitorRule
from app.services.monitoring.rule_engine import evaluate_enabled_rules

logger = get_task_logger(__name__)


@celery_app.task(name="app.tasks.monitoring.run_due_rules")
def run_due_rules() -> dict:
    """Run due monitoring rules; automatic actions are restricted to Mock plans."""
    redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    db = SessionLocal()
    totals = {"rules_due": 0, "rules_run": 0, "plans_checked": 0, "alerts_created": 0, "plans_auto_paused": 0, "plans_budget_reduced": 0, "plans_auto_action_skipped": 0, "plans_auto_action_blocked": 0, "locks_skipped": 0}

    try:
        now = utc_now()
        enabled_rules = db.scalars(
            select(MonitorRule).where(MonitorRule.enabled.is_(True)).order_by(
                MonitorRule.priority.asc(), MonitorRule.id.asc()
            )
        ).all()
        due_rules = [
            rule for rule in enabled_rules
            if rule.last_checked_at is None
            or rule.last_checked_at <= now - timedelta(minutes=rule.interval_minutes)
        ]
        totals["rules_due"] = len(due_rules)

        for candidate in due_rules:
            lock_key = f"qianchuan:monitor:rule:{candidate.id}"
            lock = redis_client.lock(lock_key, timeout=max(candidate.interval_minutes * 60, 120))
            acquired = lock.acquire(blocking=False)
            if not acquired:
                totals["locks_skipped"] += 1
                continue

            try:
                rule = db.get(MonitorRule, candidate.id)
                if rule is None or not rule.enabled:
                    continue
                if rule.last_checked_at and rule.last_checked_at > utc_now() - timedelta(minutes=rule.interval_minutes):
                    continue

                result = evaluate_enabled_rules(db, rule_ids=[rule.id])
                totals["rules_run"] += 1
                totals["plans_checked"] += result["plans_checked"]
                totals["alerts_created"] += result["alerts_created"]
                totals["plans_auto_paused"] += result.get("plans_auto_paused", 0)
                totals["plans_budget_reduced"] += result.get("plans_budget_reduced", 0)
                totals["plans_auto_action_skipped"] += result.get("plans_auto_action_skipped", 0)
                totals["plans_auto_action_blocked"] += result.get("plans_auto_action_blocked", 0)
                rule.last_checked_at = utc_now()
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
