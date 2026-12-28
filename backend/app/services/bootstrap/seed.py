from datetime import datetime, timedelta
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdvertiserAccount, AdPlan, MonitorRule


def seed_demo_data(db: Session) -> None:
    if db.scalar(select(AdvertiserAccount.id).limit(1)) is not None:
        return

    accounts = [
        AdvertiserAccount(account_id="MOCK-AD-001", account_name="演示账户 A", is_mock=True),
        AdvertiserAccount(account_id="MOCK-AD-002", account_name="演示账户 B", is_mock=True),
    ]
    db.add_all(accounts)
    db.flush()

    now = utc_now()
    plans = [
        AdPlan(account_id=accounts[0].id, plan_id="PLAN-1001", plan_name="春季爆款短视频计划", product_name="家居收纳盒", status="RUNNING", spend=Decimal("186.50"), revenue=Decimal("210.00"), roi=Decimal("1.1260"), data_updated_at=now, is_mock=True),
        AdPlan(account_id=accounts[0].id, plan_id="PLAN-1002", plan_name="厨房用品测款计划", product_name="厨房置物架", status="RUNNING", spend=Decimal("82.30"), revenue=Decimal("160.00"), roi=Decimal("1.9441"), data_updated_at=now, is_mock=True),
        AdPlan(account_id=accounts[1].id, plan_id="PLAN-2001", plan_name="收纳用品放量计划", product_name="衣柜分层架", status="PAUSED", spend=Decimal("235.00"), revenue=Decimal("260.00"), roi=Decimal("1.1064"), data_updated_at=now - timedelta(minutes=3), is_mock=True),
        AdPlan(account_id=accounts[1].id, plan_id="PLAN-2002", plan_name="日用百货测试计划", product_name="便携清洁刷", status="RUNNING", spend=Decimal("145.00"), revenue=Decimal("310.00"), roi=Decimal("2.1379"), data_updated_at=now, is_mock=True),
    ]
    db.add_all(plans)
    db.add(MonitorRule(name="默认 ROI 止损规则", interval_minutes=10, stat_window="TODAY", min_spend=Decimal("100"), roi_operator="LT", roi_threshold=Decimal("1.5"), action_type="PAUSE", enabled=True, auto_execute=False, data_max_age_minutes=30, cooldown_minutes=60, priority=100))
    db.commit()
