"""Delivery task and immutable task-product snapshot models."""

from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryTask(Base):
    __tablename__ = "delivery_task"
    __table_args__ = (
        UniqueConstraint("task_no", name="uq_delivery_task_task_no"),
        CheckConstraint("status IN ('DRAFT', 'PENDING', 'RUNNING', 'PAUSED', 'COMPLETED', 'FAILED', 'CANCELLED')", name="ck_delivery_task_status"),
        CheckConstraint("strategy_version > 0", name="ck_delivery_task_strategy_version_positive"),
        Index("ix_delivery_task_account_status", "account_id", "status"),
        Index("ix_delivery_task_strategy_created", "strategy_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_no: Mapped[str] = mapped_column(String(50), nullable=False)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("delivery_strategy.id"), nullable=False)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), nullable=False)
    strategy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    decision_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    objective: Mapped[str] = mapped_column(String(30), nullable=False)
    strategy_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    is_mock: Mapped[bool] = mapped_column(nullable=False, default=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class DeliveryTaskProduct(Base):
    __tablename__ = "delivery_task_product"
    __table_args__ = (
        UniqueConstraint("task_id", "product_id", name="uq_delivery_task_product"),
        CheckConstraint("priority >= 1", name="ck_delivery_task_product_priority_positive"),
        Index("ix_delivery_task_product_account_product", "account_product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("delivery_task.id"), nullable=False)
    strategy_product_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_strategy_product.id"), nullable=True)
    account_product_id: Mapped[int] = mapped_column(ForeignKey("account_product.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    target_roi: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    cost_version_id: Mapped[int | None] = mapped_column(ForeignKey("product_cost.id"), nullable=True)
    cost_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
