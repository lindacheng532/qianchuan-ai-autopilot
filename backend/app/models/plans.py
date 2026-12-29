from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AdPlan(Base):
    __tablename__ = "ad_plan"
    __table_args__ = (
        UniqueConstraint("account_id", "plan_id", name="uq_account_plan"),
        UniqueConstraint("delivery_execution_id", "product_id", name="uq_ad_plan_execution_product"),
        Index("ix_ad_plan_product_id", "product_id"),
        Index("ix_ad_plan_delivery_task_id", "delivery_task_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), index=True)
    plan_id: Mapped[str] = mapped_column(String(64), index=True)
    plan_name: Mapped[str] = mapped_column(String(200))
    product_name: Mapped[str] = mapped_column(String(200), default="")
    product_id: Mapped[int | None] = mapped_column(ForeignKey("product.id", name="fk_ad_plan_product_id_product"), nullable=True)
    delivery_task_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_task.id"), nullable=True)
    delivery_execution_id: Mapped[int | None] = mapped_column(ForeignKey("delivery_execution_record.id"), nullable=True)
    daily_budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="RUNNING")
    spend: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    roi: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0"))
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversion_orders: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stat_window: Mapped[str] = mapped_column(String(32), default="TODAY")
    data_updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    is_mock: Mapped[bool] = mapped_column(default=True)

    account: Mapped["AdvertiserAccount"] = relationship(back_populates="plans")
