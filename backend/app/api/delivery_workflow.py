"""Delivery task, budget, decision and mock execution endpoints."""
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.delivery_workflow import (
    BudgetAdjustmentOut, BudgetAllocationOut, BudgetAllocationUpdate, BudgetPlanOut, BudgetPlanUpdate,
    DeliveryAccountConfigOut, DeliveryAccountConfigUpdate,
    DecisionOut, DecisionReview, DeliveryTaskCreate, DeliveryTaskOut,
    ExecutionOut, HumanDecisionCreate,
)
from app.services import delivery_workflow as service

router = APIRouter(prefix="/delivery", tags=["delivery-workflow"])


def _handle(exc: service.DeliveryWorkflowError):
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


def _commit(db: Session):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="数据冲突，请刷新后重试") from exc


@router.get("/accounts/{account_id}/config", response_model=DeliveryAccountConfigOut)
def get_account_config(account_id: int, db: Session = Depends(get_db)):
    try:
        row = service.get_account_config(db, account_id)
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.put("/accounts/{account_id}/config", response_model=DeliveryAccountConfigOut)
def update_account_config(
    account_id: int, payload: DeliveryAccountConfigUpdate, db: Session = Depends(get_db)
):
    try:
        values = payload.model_dump(exclude_unset=True, exclude_none=True)
        if not values:
            raise HTTPException(status_code=422, detail="至少提供一个需要更新的账户配置")
        row = service.update_account_config(db, account_id, values)
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks", response_model=list[DeliveryTaskOut])
def list_tasks(account_id: int | None = None, db: Session = Depends(get_db)):
    return service.list_tasks(db, account_id)


@router.post("/tasks", response_model=DeliveryTaskOut, status_code=201)
def create_task(payload: DeliveryTaskCreate, db: Session = Depends(get_db)):
    try:
        row = service.create_task(db, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks/{task_id}", response_model=DeliveryTaskOut)
def get_task(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.get_task(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    try:
        service.delete_task(db, task_id)
        _commit(db)
        return {"deleted": True}
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks/{task_id}/products")
def list_task_products(task_id: int, db: Session = Depends(get_db)):
    try:
        rows = service.list_task_products(db, task_id)
        return [{
            "id": row.id, "task_id": row.task_id, "product_id": row.product_id,
            "product_name_snapshot": row.product_name_snapshot, "priority": row.priority,
            "target_roi": str(row.target_roi) if row.target_roi is not None else None,
            "cost_version_id": row.cost_version_id, "cost_snapshot": row.cost_snapshot,
            "status": row.status,
        } for row in rows]
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.get("/tasks/{task_id}/budget", response_model=BudgetPlanOut)
def get_budget(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.get_budget_plan(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.patch("/tasks/{task_id}/budget", response_model=BudgetPlanOut)
def update_budget(task_id: int, payload: BudgetPlanUpdate, db: Session = Depends(get_db)):
    try:
        row = service.update_budget_plan(db, task_id, payload.model_dump(exclude_none=True))
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks/{task_id}/budget/adjustments", response_model=list[BudgetAdjustmentOut])
def list_budget_adjustments(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.list_budget_adjustments(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.get("/tasks/{task_id}/budget/allocations", response_model=list[BudgetAllocationOut])
def list_allocations(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.list_allocations(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.put("/tasks/{task_id}/budget/allocations", response_model=list[BudgetAllocationOut])
def update_allocations(task_id: int, payload: BudgetAllocationUpdate, db: Session = Depends(get_db)):
    try:
        rows = service.update_allocations(db, task_id, payload.model_dump())
        _commit(db)
        return rows
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks/{task_id}/decisions", response_model=list[DecisionOut])
def list_decisions(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.list_decisions(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)


@router.post("/tasks/{task_id}/decisions/manual", response_model=DecisionOut, status_code=201)
def create_human_decision(task_id: int, payload: HumanDecisionCreate, db: Session = Depends(get_db)):
    try:
        row = service.create_human_decision(db, task_id, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.post("/decisions/{decision_id}/review", response_model=DecisionOut)
def review_decision(decision_id: int, payload: DecisionReview, db: Session = Depends(get_db)):
    try:
        row = service.review_decision(db, decision_id, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.post("/decisions/{decision_id}/execute", response_model=ExecutionOut)
def execute_decision(
    decision_id: int,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=100),
    db: Session = Depends(get_db),
):
    try:
        row = service.execute_decision(db, decision_id, idempotency_key)
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryWorkflowError as exc:
        db.rollback()
        _handle(exc)


@router.get("/tasks/{task_id}/executions", response_model=list[ExecutionOut])
def list_executions(task_id: int, db: Session = Depends(get_db)):
    try:
        return service.list_executions(db, task_id)
    except service.DeliveryWorkflowError as exc:
        _handle(exc)
