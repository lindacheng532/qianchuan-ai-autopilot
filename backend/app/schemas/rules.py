from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    interval_minutes: int = Field(default=10, ge=1, le=1440)
    stat_window: str = "TODAY"
    min_spend: Decimal = Field(default=Decimal("100"), ge=0)
    roi_operator: str = "LT"
    roi_threshold: Decimal = Field(default=Decimal("1.5"), ge=0)
    action_type: str = "PAUSE"
    budget_decrease_percent: Decimal = Field(default=Decimal("20"), gt=0, le=90)
    min_daily_budget: Decimal = Field(default=Decimal("10"), ge=0)
    enabled: bool = True
    auto_execute: bool = False
    is_mock: bool = True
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
    budget_decrease_percent: Decimal
    min_daily_budget: Decimal
    enabled: bool
    auto_execute: bool
    is_mock: bool
    data_max_age_minutes: int
    cooldown_minutes: int
    priority: int
    version: int
    account_ids: list[int] | None = None
    ad_plan_ids: list[int] | None = None
