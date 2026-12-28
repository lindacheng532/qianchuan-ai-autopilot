"""Product-center persistence models.

Product identity is platform-scoped. Stores belong to a Qianchuan login account;
advertising accounts may promote the same product independently through account_product.
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, Integer, JSON, Numeric, String, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Store(Base):
    __tablename__ = "store"
    __table_args__ = (
        UniqueConstraint("platform", "external_store_id", name="uq_store_platform_external"),
        Index("ix_store_login_account_id", "login_account_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), default="QIANCHUAN")
    external_store_id: Mapped[str] = mapped_column(String(96))
    store_name: Mapped[str] = mapped_column(String(160))
    login_account_id: Mapped[int | None] = mapped_column(ForeignKey("qianchuan_login_account.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Product(Base):
    __tablename__ = "product"
    __table_args__ = (
        UniqueConstraint("platform", "external_product_id", name="uq_product_platform_external"),
        Index("ix_product_name", "product_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), default="QIANCHUAN")
    external_product_id: Mapped[str] = mapped_column(String(96))
    product_name: Mapped[str] = mapped_column(String(200))
    product_code: Mapped[str | None] = mapped_column(String(96), nullable=True)
    category: Mapped[str | None] = mapped_column(String(96), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    cover_image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StoreProduct(Base):
    __tablename__ = "store_product"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_store_product"),
        Index("ix_store_product_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("store.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    external_listing_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    listing_status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    listed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    unlisted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AccountProduct(Base):
    __tablename__ = "account_product"
    __table_args__ = (
        UniqueConstraint("account_id", "product_id", name="uq_account_product"),
        Index("ix_account_product_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    first_promoted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_promoted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProductCost(Base):
    __tablename__ = "product_cost"
    __table_args__ = (
        UniqueConstraint("product_id", "version", name="uq_product_cost_version"),
        CheckConstraint("version > 0", name="ck_product_cost_version_positive"),
        CheckConstraint(
            "purchase_cost >= 0 AND packaging_cost >= 0 AND shipping_cost >= 0 AND other_cost >= 0",
            name="ck_product_cost_amounts_nonnegative",
        ),
        CheckConstraint(
            "platform_commission_rate >= 0 AND platform_commission_rate <= 1",
            name="ck_product_cost_commission_rate_range",
        ),
        CheckConstraint("effective_to IS NULL OR effective_to > effective_from", name="ck_product_cost_effective_range"),
        Index("ix_product_cost_product_effective", "product_id", "effective_from"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    purchase_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    packaging_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    shipping_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    platform_commission_rate: Mapped[Decimal] = mapped_column(Numeric(8, 5), default=Decimal("0"))
    other_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    effective_from: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    change_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProductMetricSnapshot(Base):
    __tablename__ = "product_metric_snapshot"
    __table_args__ = (
        ForeignKeyConstraint(
            ["store_id", "product_id"],
            ["store_product.store_id", "store_product.product_id"],
            name="fk_product_metric_store_product",
        ),
        Index("ix_product_metric_product_captured", "product_id", "captured_at"),
        Index("ix_product_metric_store_captured", "store_id", "captured_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(Integer, nullable=False)
    store_id: Mapped[int] = mapped_column(Integer, nullable=False)
    stat_window: Mapped[str] = mapped_column(String(32), default="TODAY")
    order_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    paid_order_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gross_revenue: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    refund_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    product_views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_clicks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="MOCK")
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    quality_status: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    quality_flags: Mapped[list] = mapped_column(JSON, default=list)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
