from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: str
    account_name: str
    platform: str
    status: str
    is_mock: bool


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    plan_id: str
    plan_name: str
    product_name: str
    status: str
    spend: Decimal
    revenue: Decimal
    roi: Decimal
    stat_window: str
    data_updated_at: datetime
    is_mock: bool


class MockPlanUpdate(BaseModel):
    spend: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    roi: Decimal = Field(ge=0, max_digits=10, decimal_places=4)
    data_age_minutes: int = Field(ge=0, le=10080)
    status: str = Field(pattern="^(RUNNING|PAUSED)$")


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    interval_minutes: int = Field(default=10, ge=1, le=1440)
    stat_window: str = "TODAY"
    min_spend: Decimal = Field(default=Decimal("100"), ge=0)
    roi_operator: str = "LT"
    roi_threshold: Decimal = Field(default=Decimal("1.5"), ge=0)
    action_type: str = "PAUSE"
    enabled: bool = True
    auto_execute: bool = False
    data_max_age_minutes: int = Field(default=30, ge=1, le=1440)
    cooldown_minutes: int = Field(default=60, ge=0, le=10080)
    priority: int = Field(default=100, ge=1, le=10000)
    account_ids: list[int] | None = None
    ad_plan_ids: list[int] | None = None


class RuleUpdate(RuleCreate):
    pass


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    interval_minutes: int
    stat_window: str
    min_spend: Decimal
    roi_operator: str
    roi_threshold: Decimal
    action_type: str
    enabled: bool
    auto_execute: bool
    data_max_age_minutes: int
    cooldown_minutes: int
    priority: int
    version: int
    account_ids: list[int] | None = None
    ad_plan_ids: list[int] | None = None


class AlertBatchUpdate(BaseModel):
    alert_ids: list[int] = Field(min_length=1, max_length=200)
    action: str = Field(pattern="^(acknowledge|resolve)$")
