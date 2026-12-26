from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AdvertiserAccount(Base):
    __tablename__ = "advertiser_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    account_name: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str] = mapped_column(String(32), default="QIANCHUAN")
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    plans: Mapped[list["AdPlan"]] = relationship(back_populates="account")


class AdPlan(Base):
    __tablename__ = "ad_plan"
    __table_args__ = (UniqueConstraint("account_id", "plan_id", name="uq_account_plan"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), index=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    plan_name: Mapped[str] = mapped_column(String(200))
    product_name: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(24), default="RUNNING")
    spend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    roi: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0"))
    stat_window: Mapped[str] = mapped_column(String(32), default="TODAY")
    data_updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)

    account: Mapped[AdvertiserAccount] = relationship(back_populates="plans")


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshot"
    __table_args__ = (
        UniqueConstraint("ad_plan_id", "capture_bucket", name="uq_metric_snapshot_plan_bucket"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), index=True)
    ad_plan_id: Mapped[int] = mapped_column(ForeignKey("ad_plan.id"), index=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    stat_window: Mapped[str] = mapped_column(String(32))
    spend: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    roi: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    capture_bucket: Mapped[datetime] = mapped_column(DateTime)
    quality_status: Mapped[str] = mapped_column(String(16), default="OK")
    quality_flags: Mapped[list] = mapped_column(JSON, default=list)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)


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
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_execute: Mapped[bool] = mapped_column(Boolean, default=False)
    data_max_age_minutes: Mapped[int] = mapped_column(Integer, default=30)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    account_ids: Mapped[list | None] = mapped_column(JSON, nullable=True, default=None)
    ad_plan_ids: Mapped[list | None] = mapped_column(JSON, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AlertEvent(Base):
    __tablename__ = "alert_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), index=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("monitor_rule.id"), nullable=True)
    level: Mapped[str] = mapped_column(String(16), default="WARNING")
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OperationLog(Base):
    __tablename__ = "operation_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), index=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    operation: Mapped[str] = mapped_column(String(32))
    result: Mapped[str] = mapped_column(String(24))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
