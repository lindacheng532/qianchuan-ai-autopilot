from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import DateTime, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MonitorRule(Base):
    __tablename__ = "monitor_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    interval_minutes: Mapped[int] = mapped_column(Integer, default=10)
    stat_window: Mapped[str] = mapped_column(String(32), default="TODAY")
    min_spend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("100.00"))
    roi_operator: Mapped[str] = mapped_column(String(8), default="LT")
    roi_threshold: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("1.5"))
    action_type: Mapped[str] = mapped_column(String(24), default="PAUSE")
    budget_decrease_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("20.00"))
    min_daily_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("10.00"))
    enabled: Mapped[bool] = mapped_column(default=True)
    auto_execute: Mapped[bool] = mapped_column(default=False)
    is_mock: Mapped[bool] = mapped_column(default=True)
    data_max_age_minutes: Mapped[int] = mapped_column(Integer, default=30)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    account_ids: Mapped[list | None] = mapped_column(JSON, nullable=True, default=None)
    ad_plan_ids: Mapped[list | None] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
