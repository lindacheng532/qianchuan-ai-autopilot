from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AccountProduct, AdPlan, Product, StoreProduct
from app.schemas.plans import MockPlanUpdate, PlanOut, PlanProductLinkUpdate
from app.services.mock_data.metrics import apply_mock_funnel_metrics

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


@router.patch("/records/{plan_record_id}/product", response_model=PlanOut)
def link_plan_product(
    plan_record_id: int,
    payload: PlanProductLinkUpdate,
    db: Session = Depends(get_db),
):
    """Link an ad plan to an existing platform-synced product without changing platform identity."""
    plan = db.get(AdPlan, plan_record_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="广告计划不存在")

    if payload.product_id is None:
        plan.product_id = None
    else:
        product = db.get(Product, payload.product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="商品不存在")
        if product.status != "ACTIVE":
            raise HTTPException(status_code=422, detail="停用商品不能关联广告计划")
        store_product = db.scalar(
            select(StoreProduct.id).where(StoreProduct.product_id == product.id).limit(1)
        )
        if store_product is None:
            raise HTTPException(status_code=422, detail="只能关联已同步到店铺的商品")
        account_product = db.scalar(
            select(AccountProduct).where(
                AccountProduct.account_id == plan.account_id,
                AccountProduct.product_id == product.id,
                AccountProduct.status == "ACTIVE",
            )
        )
        if account_product is None:
            raise HTTPException(
                status_code=422,
                detail="请先在商品管理中将该商品关联到广告计划所属账户",
            )
        plan.product_id = product.id

    db.commit()
    db.refresh(plan)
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
    apply_mock_funnel_metrics(plan)
    plan.data_updated_at = utc_now() - timedelta(minutes=payload.data_age_minutes)
    plan.status = payload.status
    db.commit()
    db.refresh(plan)
    return plan
