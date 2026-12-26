"""Delivery budget plans, allocations and audit history."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryBudgetPlan(Base):
    __tablename__ = "delivery_budget_plan"
    __table_args__ = (
        UniqueConstraint("task_id", name="uq_delivery_budget_plan_task"),
        CheckConstraint("total_budget >= 0 AND daily_budget >= 0", name="ck_delivery_budget_plan_nonnegative"),
        CheckConstraint("allocation_mode IN ('MANUAL', 'PRIORITY', 'AI_OPTIMIZED')", name="ck_delivery_budget_plan_allocation_mode"),
        CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'PAUSED', 'CLOSED')", name="ck_delivery_budget_plan_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("delivery_task.id"), nullable=False)
    total_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    daily_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocation_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="MANUAL")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class DeliveryBudgetAllocation(Base):
    __tablename__ = "delivery_budget_allocation"
    __table_args__ = (
        UniqueConstraint("budget_plan_id", "task_product_id", name="uq_delivery_budget_allocation_product"),
        CheckConstraint("allocated_budget >= 0 AND spent_amount >= 0", name="ck_delivery_budget_allocation_nonnegative"),
        Index("ix_delivery_budget_allocation_task_product", "task_product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    budget_plan_id: Mapped[int] = mapped_column(ForeignKey("delivery_budget_plan.id"), nullable=False)
    task_product_id: Mapped[int] = mapped_column(ForeignKey("delivery_task_product.id"), nullable=False)
    allocated_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    spent_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class DeliveryBudgetAdjustment(Base):
    __tablename__ = "delivery_budget_adjustment"
    __table_args__ = (
        CheckConstraint("adjustment_scope IN ('PLAN', 'PRODUCT')", name="ck_delivery_budget_adjustment_scope"),
        CheckConstraint("previous_amount >= 0 AND new_amount >= 0", name="ck_delivery_budget_adjustment_amounts_nonnegative"),
        Index("ix_delivery_budget_adjustment_plan_created", "budget_plan_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    budget_plan_id: Mapped[int] = mapped_column(ForeignKey("delivery_budget_plan.id"), nullable=False)
    allocation_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_budget_allocation.id"), nullable=True)
    adjustment_scope: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    new_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    operator_type: Mapped[str] = mapped_column(String(20), nullable=False)
    operator_id: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
