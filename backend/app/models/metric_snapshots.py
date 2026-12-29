from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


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
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversion_orders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    capture_bucket: Mapped[datetime] = mapped_column(DateTime)
    quality_status: Mapped[str] = mapped_column(String(16), default="OK")
    quality_flags: Mapped[list] = mapped_column(JSON, default=list)
    is_mock: Mapped[bool] = mapped_column(default=True)
