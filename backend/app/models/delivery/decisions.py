"""AI and human delivery decision records."""

from datetime import datetime
from app.core.time import utc_now

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryDecision(Base):
    __tablename__ = "delivery_decision"
    __table_args__ = (
        CheckConstraint("decision_source IN ('AI', 'HUMAN')", name="ck_delivery_decision_source"),
        CheckConstraint("status IN ('GENERATED', 'PENDING_REVIEW', 'APPROVED', 'REJECTED', 'EXECUTING', 'EXECUTED', 'FAILED')", name="ck_delivery_decision_status"),
        Index("ix_delivery_decision_task_created", "task_id", "created_at"),
        Index("ix_delivery_decision_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("delivery_task.id"), nullable=False)
    decision_type: Mapped[str] = mapped_column(String(30), nullable=False)
    decision_source: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="GENERATED")
    recommendation: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    reasoning: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    metrics_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    reviewed_by: Mapped[int | None] = mapped_column(nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_comment: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
