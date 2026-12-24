from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.rule_engine import evaluate_enabled_rules

router = APIRouter(prefix="/monitor", tags=["monitor"])


@router.post("/run-once")
def run_monitor_once(db: Session = Depends(get_db)):
    """手动执行一轮规则检查；当前仅生成告警，不会暂停广告计划。"""
    return evaluate_enabled_rules(db)
