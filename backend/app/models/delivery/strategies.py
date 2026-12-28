"""Delivery strategy models."""

from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryStrategy(Base):
    __tablename__ = "delivery_strategy"
    __table_args__ = (
        CheckConstraint("decision_mode IN ('AI_AUTO', 'AI_ASSISTED', 'MANUAL')", name="ck_delivery_strategy_decision_mode"),
        CheckConstraint("objective IN ('ROI', 'GMV', 'ORDERS')", name="ck_delivery_strategy_objective"),
        CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'PAUSED', 'ARCHIVED')", name="ck_delivery_strategy_status"),
        CheckConstraint("version > 0", name="ck_delivery_strategy_version_positive"),
        Index("ix_delivery_strategy_account_status", "account_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), nullable=False)
    decision_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="AI_ASSISTED")
    objective: Mapped[str] = mapped_column(String(30), nullable=False, default="ROI")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    rule_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_mock: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class DeliveryStrategyProduct(Base):
    __tablename__ = "delivery_strategy_product"
    __table_args__ = (
        UniqueConstraint("strategy_id", "account_product_id", name="uq_delivery_strategy_account_product"),
        CheckConstraint("priority >= 1", name="ck_delivery_strategy_product_priority_positive"),
        CheckConstraint("target_roi IS NULL OR target_roi >= 0", name="ck_delivery_strategy_product_target_roi_nonnegative"),
        Index("ix_delivery_strategy_product_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("delivery_strategy.id"), nullable=False)
    account_product_id: Mapped[int] = mapped_column(ForeignKey("account_product.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    target_roi: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
