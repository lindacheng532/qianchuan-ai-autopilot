"""Qianchuan login identities and their advertiser-account associations.

This model stores account metadata only. OAuth tokens and credentials are deliberately
kept out of this table and must be handled by a dedicated encrypted credential store.
"""
from datetime import datetime
from app.core.time import utc_now

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QianchuanLoginAccount(Base):
    __tablename__ = "qianchuan_login_account"
    __table_args__ = (
        UniqueConstraint("platform", "login_name", name="uq_login_account_platform_name"),
        Index("ix_login_account_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="QIANCHUAN")
    login_name: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    external_user_id: Mapped[str | None] = mapped_column(String(96), nullable=True, unique=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    authorization_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNAUTHORIZED")
    authorization_method: Mapped[str] = mapped_column(String(32), nullable=False, default="OFFICIAL_OAUTH")
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class LoginAccountAdvertiserAccount(Base):
    __tablename__ = "login_account_advertiser_account"
    __table_args__ = (
        UniqueConstraint("login_account_id", "advertiser_account_id", name="uq_login_advertiser_account"),
        Index("ix_login_advertiser_advertiser_id", "advertiser_account_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    login_account_id: Mapped[int] = mapped_column(ForeignKey("qianchuan_login_account.id"), nullable=False)
    advertiser_account_id: Mapped[int] = mapped_column(ForeignKey("advertiser_account.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
