from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    plan_id: str
    plan_name: str
    product_name: str
    product_id: int | None = None\n    delivery_task_id: int | None = None\n    delivery_execution_id: int | None = None\n    daily_budget: Decimal | None = None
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


class PlanProductLinkUpdate(BaseModel):
    product_id: int | None = Field(default=None, ge=1)
