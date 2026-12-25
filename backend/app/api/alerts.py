from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AlertEvent, OperationLog
from app.schemas import AlertBatchUpdate

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _serialize(row: AlertEvent) -> dict:
    return {
        "id": row.id,
        "account_id": row.account_id,
        "plan_id": row.plan_id,
        "rule_id": row.rule_id,
        "level": row.level,
        "title": row.title,
        "message": row.message,
        "status": row.status,
        "created_at": row.created_at.replace(tzinfo=timezone.utc) if row.created_at and row.created_at.tzinfo is None else row.created_at,
    }


@router.get("")
def list_alerts(status: str | None = None, db: Session = Depends(get_db)):
    query = select(AlertEvent).order_by(AlertEvent.created_at.desc())
    if status:
        query = query.where(AlertEvent.status == status.upper())
    rows = db.scalars(query).all()
    return [_serialize(row) for row in rows]


def _transition_alert(alert_id: int, target_status: str, operation: str, db: Session) -> dict:
    row = db.scalar(
        select(AlertEvent).where(AlertEvent.id == alert_id).with_for_update()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="告警不存在")

    allowed = {
        "ACKNOWLEDGED": {"OPEN", "ACKNOWLEDGED"},
        "RESOLVED": {"OPEN", "ACKNOWLEDGED", "RESOLVED"},
    }
    if row.status not in allowed[target_status]:
        raise HTTPException(
            status_code=409,
            detail=f"当前告警状态 {row.status} 不允许执行该操作",
        )

    if row.status != target_status:
        previous_status = row.status
        row.status = target_status
        db.add(OperationLog(
            account_id=row.account_id,
            plan_id=row.plan_id,
            operation=operation,
            result="SUCCESS",
            detail={
                "alert_id": row.id,
                "title": row.title,
                "from_status": previous_status,
                "to_status": target_status,
            },
        ))
        db.commit()
        db.refresh(row)

    return _serialize(row)


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    """Mark an open alert as acknowledged; this does not perform ad operations."""
    return _transition_alert(alert_id, "ACKNOWLEDGED", "ACKNOWLEDGE_ALERT", db)


@router.post("/{alert_id}/resolve")
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    """Close an open or acknowledged alert; this does not perform ad operations."""
    return _transition_alert(alert_id, "RESOLVED", "RESOLVE_ALERT", db)


@router.post("/batch-transition")
def batch_transition_alerts(payload: AlertBatchUpdate, db: Session = Depends(get_db)):
    """Atomically acknowledge or close selected alerts; never performs ad-platform actions."""
    alert_ids = sorted(set(payload.alert_ids))
    target_status = "ACKNOWLEDGED" if payload.action == "acknowledge" else "RESOLVED"
    operation = "ACKNOWLEDGE_ALERT" if payload.action == "acknowledge" else "RESOLVE_ALERT"
    rows = db.scalars(
        select(AlertEvent)
        .where(AlertEvent.id.in_(alert_ids))
        .order_by(AlertEvent.id)
        .with_for_update()
    ).all()

    if len(rows) != len(alert_ids):
        db.rollback()
        raise HTTPException(status_code=404, detail="部分告警不存在，请刷新列表后重试")

    allowed = {"ACKNOWLEDGED": {"OPEN"}, "RESOLVED": {"OPEN", "ACKNOWLEDGED", "RESOLVED"}}
    invalid = [row.id for row in rows if row.status not in allowed[target_status]]
    if invalid:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"部分告警状态已变化，无法批量操作：{invalid}")

    changed = 0
    for row in rows:
        if row.status == target_status:
            continue
        previous_status = row.status
        row.status = target_status
        db.add(OperationLog(
            account_id=row.account_id,
            plan_id=row.plan_id,
            operation=operation,
            result="SUCCESS",
            detail={
                "alert_id": row.id,
                "title": row.title,
                "from_status": previous_status,
                "to_status": target_status,
                "batch": True,
            },
        ))
        changed += 1

    db.commit()
    return {
        "updated": changed,
        "unchanged": len(rows) - changed,
        "alerts": [_serialize(row) for row in rows],
    }
