from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdPlan
from app.schemas.plans import MockPlanUpdate, PlanOut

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



@router.patch("/{plan_id}/mock-data", response_model=PlanOut)
def update_mock_plan_data(plan_id: str, payload: MockPlanUpdate, db: Session = Depends(get_db)):
    """Update a demo plan for local testing; never writes to non-Mock plans."""
    plan = db.scalar(select(AdPlan).where(AdPlan.plan_id == plan_id))
    if plan is None:
        raise HTTPException(status_code=404, detail="广告计划不存在")
    if not plan.is_mock:
        raise HTTPException(status_code=403, detail="安全限制：只允许修改 Mock 广告计划")
    plan.spend = payload.spend
    plan.roi = payload.roi
    plan.revenue = (payload.spend * payload.roi).quantize(Decimal("0.01"))
    plan.data_updated_at = datetime.utcnow() - timedelta(minutes=payload.data_age_minutes)
    plan.status = payload.status
    db.commit()
    db.refresh(plan)
    return plan
