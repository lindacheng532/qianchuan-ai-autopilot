"""Account-level delivery guardrails inherited by strategies and products."""
from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryAccountConfig(Base):
    __tablename__ = "delivery_account_config"
    __table_args__ = (
        UniqueConstraint("account_id", name="uq_delivery_account_config_account"),
        CheckConstraint("default_decision_mode IN ('AI_AUTO', 'AI_ASSISTED', 'MANUAL')", name="ck_delivery_account_config_mode"),
        CheckConstraint("daily_budget_limit > 0 AND total_budget_limit > 0 AND product_budget_limit > 0", name="ck_delivery_account_config_budget_positive"),
        CheckConstraint("min_roi >= 0 AND max_active_products > 0", name="ck_delivery_account_config_risk_positive"),
        CheckConstraint("daily_budget_limit <= total_budget_limit AND product_budget_limit <= total_budget_limit", name="ck_delivery_account_config_budget_hierarchy"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), nullable=False)
    default_decision_mode: Mapped[str] = mapped_column(String(30), nullable=False, default="AI_ASSISTED")
    daily_budget_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("5000.00"))
    total_budget_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("50000.00"))
    product_budget_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("2000.00"))
    min_roi: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("1.0000"))
    max_active_products: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    risk_config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
