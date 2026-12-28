import sys
from pathlib import Path

# Ensure the backend package is importable regardless of pytest's selected rootdir.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import AdvertiserAccount, AdPlan, AlertEvent, MonitorRule


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def account(db_session):
    row = AdvertiserAccount(
        account_id="mock-account-001",
        account_name="测试账户",
        platform="QIANCHUAN",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture()
def plan(db_session, account):
    row = AdPlan(
        account_id=account.id,
        plan_id="PLAN-TEST-001",
        plan_name="测试计划",
        product_name="测试商品",
        status="RUNNING",
        spend=Decimal("200.00"),
        revenue=Decimal("200.00"),
        roi=Decimal("1.0000"),
        stat_window="TODAY",
        data_updated_at=utc_now(),
        is_mock=True,
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture()
def rule(db_session):
    row = MonitorRule(
        name="测试 ROI 规则",
        interval_minutes=10,
        stat_window="TODAY",
        min_spend=Decimal("100.00"),
        roi_operator="LT",
        roi_threshold=Decimal("1.5000"),
        action_type="PAUSE",
        enabled=True,
        auto_execute=False,
        data_max_age_minutes=30,
        cooldown_minutes=60,
        priority=10,
    )
    db_session.add(row)
    db_session.flush()
    return row


@pytest.fixture()
def alert(db_session, account):
    row = AlertEvent(
        account_id=account.id,
        plan_id="PLAN-TEST-001",
        level="WARNING",
        title="测试告警",
        message="仅用于自动化测试",
        status="OPEN",
    )
    db_session.add(row)
    db_session.commit()
    return row
