"""Schemas for delivery tasks, budgets, decisions and simulated execution."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DeliveryAccountConfigUpdate(BaseModel):
    default_decision_mode: Literal["AI_AUTO", "AI_ASSISTED", "MANUAL"] | None = None
    daily_budget_limit: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    total_budget_limit: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    product_budget_limit: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    min_roi: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=4)
    max_active_products: int | None = Field(default=None, ge=1, le=10000)
    risk_config: dict | None = None


class DeliveryAccountConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    account_id: int
    default_decision_mode: str
    daily_budget_limit: Decimal
    total_budget_limit: Decimal
    product_budget_limit: Decimal
    min_roi: Decimal
    max_active_products: int
    risk_config: dict
    is_mock: bool


class DeliveryTaskCreate(BaseModel):
    strategy_id: int = Field(gt=0)
    total_budget: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    daily_budget: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    allocation_mode: Literal["MANUAL", "PRIORITY", "AI_OPTIMIZED"] = "PRIORITY"


class BudgetPlanUpdate(BaseModel):
    total_budget: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    daily_budget: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    reason: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def require_budget_change(self):
        if self.total_budget is None and self.daily_budget is None:
            raise ValueError("至少提供总预算或每日预算")
        return self


class BudgetAllocationUpdate(BaseModel):
    allocations: list[dict]
    reason: str = Field(min_length=1, max_length=500)


class BudgetPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    total_budget: Decimal
    daily_budget: Decimal
    allocation_mode: str
    status: str


class BudgetAllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    budget_plan_id: int
    task_product_id: int
    allocated_budget: Decimal
    spent_amount: Decimal


class BudgetAdjustmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    budget_plan_id: int
    allocation_id: int | None
    adjustment_scope: str
    previous_amount: Decimal
    new_amount: Decimal
    reason: str
    operator_type: str
    created_at: datetime


class DeliveryTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_no: str
    strategy_id: int
    account_id: int
    strategy_version: int
    decision_mode: str
    objective: str
    strategy_snapshot: dict
    status: str
    is_mock: bool
    created_at: datetime


class DecisionReview(BaseModel):
    approved: bool
    comment: str | None = Field(default=None, max_length=1000)


class HumanDecisionCreate(BaseModel):
    decision_type: Literal["START"] = "START"
    total_budget: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    daily_budget: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    reasoning: str = Field(min_length=1, max_length=1000)


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    decision_type: str
    decision_source: str
    status: str
    recommendation: dict
    reasoning: str | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_comment: str | None
    created_at: datetime


class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    execution_no: str
    idempotency_key: str
    task_id: int
    decision_id: int
    execution_type: str
    status: str
    request_snapshot: dict
    result_snapshot: dict
    error_message: str | None
    is_simulated: bool
    created_at: datetime
