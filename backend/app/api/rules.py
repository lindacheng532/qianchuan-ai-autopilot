from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import AdPlan, AdvertiserAccount, MonitorRule
from app.schemas.rules import RuleCreate, RuleOut, RuleUpdate

router = APIRouter(prefix="/rules", tags=["rules"])


def _validate_scope(db: Session, account_ids: list[int] | None, ad_plan_ids: list[int] | None, is_mock: bool) -> None:
    account_ids = sorted(set(account_ids or []))
    ad_plan_ids = sorted(set(ad_plan_ids or []))
    if account_ids:
        found = set(db.scalars(select(AdvertiserAccount.id).where(AdvertiserAccount.id.in_(account_ids))).all())
        missing = set(account_ids) - found
        if missing:
            raise HTTPException(status_code=422, detail=f"账户不存在：{sorted(missing)}")
        source_mismatch = db.scalars(
            select(AdvertiserAccount.id).where(
                AdvertiserAccount.id.in_(account_ids),
                AdvertiserAccount.is_mock.is_not(is_mock),
            )
        ).all()
        if source_mismatch:
            raise HTTPException(status_code=422, detail=f"所选账户的数据来源与规则不一致：{source_mismatch}")
    if ad_plan_ids:
        plans = db.scalars(select(AdPlan).where(AdPlan.id.in_(ad_plan_ids))).all()
        found_ids = {plan.id for plan in plans}
        missing = set(ad_plan_ids) - found_ids
        if missing:
            raise HTTPException(status_code=422, detail=f"广告计划不存在：{sorted(missing)}")
        wrong_source = [plan.id for plan in plans if plan.is_mock != is_mock]
        if wrong_source:
            raise HTTPException(status_code=422, detail=f"所选计划的数据来源与规则不一致：{wrong_source}")
        if account_ids:
            invalid = [plan.id for plan in plans if plan.account_id not in account_ids]
            if invalid:
                raise HTTPException(status_code=422, detail=f"计划不属于所选账户：{invalid}")


def _normalize_scope(payload: RuleCreate | RuleUpdate) -> dict:
    values = payload.model_dump()
    values["account_ids"] = sorted(set(values.get("account_ids") or [])) or None
    values["ad_plan_ids"] = sorted(set(values.get("ad_plan_ids") or [])) or None
    return values


def _validate_execution_mode(is_mock: bool, auto_execute: bool) -> None:
    if auto_execute and not is_mock:
        raise HTTPException(status_code=422, detail="真实平台规则禁止自动执行；自动执行仅限 Mock 沙箱。")


@router.get("", response_model=list[RuleOut])
def list_rules(db: Session = Depends(get_db)):
    return db.scalars(select(MonitorRule).order_by(MonitorRule.priority.asc(), MonitorRule.id.asc())).all()


@router.post("", response_model=RuleOut, status_code=201)
def create_rule(payload: RuleCreate, db: Session = Depends(get_db)):
    if payload.roi_operator not in {"LT", "LTE", "GT", "GTE"}:
        raise HTTPException(status_code=422, detail="roi_operator 仅支持 LT/LTE/GT/GTE")
    if payload.action_type not in {"PAUSE", "REDUCE_BUDGET"}:
        raise HTTPException(status_code=422, detail="action_type 仅支持 PAUSE 或 REDUCE_BUDGET")
    _validate_execution_mode(payload.is_mock, payload.auto_execute)
    values = _normalize_scope(payload)
    _validate_scope(db, values["account_ids"], values["ad_plan_ids"], values["is_mock"])
    rule = MonitorRule(**values)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.put("/{rule_id}", response_model=RuleOut)
def update_rule(rule_id: int, payload: RuleUpdate, db: Session = Depends(get_db)):
    rule = db.get(MonitorRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="规则不存在")
    if payload.roi_operator not in {"LT", "LTE", "GT", "GTE"}:
        raise HTTPException(status_code=422, detail="roi_operator 仅支持 LT/LTE/GT/GTE")
    if payload.action_type not in {"PAUSE", "REDUCE_BUDGET"}:
        raise HTTPException(status_code=422, detail="action_type 仅支持 PAUSE 或 REDUCE_BUDGET")
    _validate_execution_mode(payload.is_mock, payload.auto_execute)
    values = _normalize_scope(payload)
    _validate_scope(db, values["account_ids"], values["ad_plan_ids"], values["is_mock"])
    for key, value in values.items():
        setattr(rule, key, value)
    rule.version += 1
    db.commit()
    db.refresh(rule)
    return rule
