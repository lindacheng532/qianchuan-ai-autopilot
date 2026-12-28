from datetime import datetime
from app.core.time import utc_now

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AdvertiserAccount(Base):
    __tablename__ = "advertiser_account"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    account_name: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str] = mapped_column(String(32), default="QIANCHUAN")
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    plans: Mapped[list["AdPlan"]] = relationship(back_populates="account")
