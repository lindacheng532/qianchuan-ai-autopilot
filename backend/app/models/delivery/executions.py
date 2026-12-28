"""Simulated delivery execution audit records."""

from datetime import datetime
from app.core.time import utc_now

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryExecutionRecord(Base):
    __tablename__ = "delivery_execution_record"
    __table_args__ = (
        UniqueConstraint("execution_no", name="uq_delivery_execution_no"),
        UniqueConstraint("idempotency_key", name="uq_delivery_execution_idempotency_key"),
        CheckConstraint("status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')", name="ck_delivery_execution_status"),
        Index("ix_delivery_execution_task_created", "task_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    execution_no: Mapped[str] = mapped_column(String(50), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    task_id: Mapped[int] = mapped_column(ForeignKey("delivery_task.id"), nullable=False)
    decision_id: Mapped[int] = mapped_column(ForeignKey("delivery_decision.id"), nullable=False)
    execution_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    request_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    result_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(nullable=False, default=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
