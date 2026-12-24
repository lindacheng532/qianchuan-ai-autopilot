from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdPlan
from app.schemas import PlanOut

router = APIRouter(prefix="/plans", tags=["plans"])


@router.get("", response_model=list[PlanOut])
def list_plans(account_id: int | None = Query(default=None), status: str | None = Query(default=None), db: Session = Depends(get_db)):
    query = select(AdPlan).order_by(AdPlan.id)
    if account_id is not None:
        query = query.where(AdPlan.account_id == account_id)
    if status:
        query = query.where(AdPlan.status == status.upper())
    return db.scalars(query).all()


@router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = db.scalar(select(AdPlan).where(AdPlan.plan_id == plan_id))
    if plan is None:
        raise HTTPException(status_code=404, detail="广告计划不存在")
    return plan
