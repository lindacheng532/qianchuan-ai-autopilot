from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import MonitorRule
from app.schemas import RuleCreate, RuleOut, RuleUpdate

router = APIRouter(prefix="/rules", tags=["rules"])


@router.get("", response_model=list[RuleOut])
def list_rules(db: Session = Depends(get_db)):
    return db.scalars(select(MonitorRule).order_by(MonitorRule.priority.asc(), MonitorRule.id.asc())).all()


@router.post("", response_model=RuleOut, status_code=201)
def create_rule(payload: RuleCreate, db: Session = Depends(get_db)):
    if payload.roi_operator not in {"LT", "LTE", "GT", "GTE"}:
        raise HTTPException(status_code=422, detail="roi_operator 仅支持 LT/LTE/GT/GTE")
    if payload.action_type != "PAUSE":
        raise HTTPException(status_code=422, detail="当前版本仅支持 PAUSE 告警动作")
    if payload.auto_execute:
        raise HTTPException(status_code=422, detail="当前开发阶段禁止开启自动执行")
    rule = MonitorRule(**payload.model_dump())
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
    if payload.action_type != "PAUSE":
        raise HTTPException(status_code=422, detail="当前版本仅支持 PAUSE 告警动作")
    if payload.auto_execute:
        raise HTTPException(status_code=422, detail="当前开发阶段禁止开启自动执行")
    for key, value in payload.model_dump().items():
        setattr(rule, key, value)
    rule.version += 1
    db.commit()
    db.refresh(rule)
    return rule
