from datetime import timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdvertiserAccount, OperationLog

router = APIRouter(prefix="/operation-logs", tags=["operation-logs"])


@router.get("")
def list_operation_logs(
    account_id: int | None = None,
    plan_id: str | None = None,
    operation: str | None = None,
    result: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Read-only audit trail. This endpoint never performs platform operations."""
    query = (
        select(OperationLog, AdvertiserAccount.account_name)
        .join(AdvertiserAccount, AdvertiserAccount.id == OperationLog.account_id)
        .order_by(OperationLog.created_at.desc(), OperationLog.id.desc())
    )
    count_query = select(func.count(OperationLog.id))
    if account_id is not None:
        query = query.where(OperationLog.account_id == account_id)
        count_query = count_query.where(OperationLog.account_id == account_id)
    if plan_id:
        query = query.where(OperationLog.plan_id == plan_id.strip())
        count_query = count_query.where(OperationLog.plan_id == plan_id.strip())
    if operation:
        query = query.where(OperationLog.operation == operation.strip().upper())
        count_query = count_query.where(OperationLog.operation == operation.strip().upper())
    if result:
        query = query.where(OperationLog.result == result.strip().upper())
        count_query = count_query.where(OperationLog.result == result.strip().upper())

    total = db.scalar(count_query) or 0
    rows = db.execute(query.offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for log, account_name in rows:
        created_at = log.created_at
        if created_at and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        items.append({
            "id": log.id,
            "account_id": log.account_id,
            "account_name": account_name,
            "plan_id": log.plan_id,
            "operation": log.operation,
            "result": log.result,
            "detail": log.detail or {},
            "created_at": created_at,
        })
    return {"items": items, "total": total, "page": page, "page_size": page_size}
