from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AlertEvent

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def list_alerts(status: str | None = None, db: Session = Depends(get_db)):
    query = select(AlertEvent).order_by(AlertEvent.created_at.desc())
    if status:
        query = query.where(AlertEvent.status == status.upper())
    rows = db.scalars(query).all()
    return [{
        "id": row.id,
        "account_id": row.account_id,
        "plan_id": row.plan_id,
        "rule_id": row.rule_id,
        "level": row.level,
        "title": row.title,
        "message": row.message,
        "status": row.status,
        "created_at": row.created_at,
    } for row in rows]
