"""Pydantic schemas for delivery strategy management."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DecisionMode = Literal["AI_AUTO", "AI_ASSISTED", "MANUAL"]
Objective = Literal["ROI", "GMV", "ORDERS"]
StrategyStatus = Literal["DRAFT", "ACTIVE", "PAUSED", "ARCHIVED"]


class DeliveryStrategyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    account_id: int = Field(gt=0)
    decision_mode: DecisionMode = "AI_ASSISTED"
    objective: Objective = "ROI"
    description: str | None = Field(default=None, max_length=1000)
    rule_config: dict = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("策略名称不能为空")
        return value

    @field_validator("description")
    @classmethod
    def strip_description(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class DeliveryStrategyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    decision_mode: DecisionMode | None = None
    objective: Objective | None = None
    description: str | None = Field(default=None, max_length=1000)
    rule_config: dict | None = None

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要更新的字段")
        for field in ("name", "decision_mode", "objective", "description", "rule_config"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} 不能为 null")
        if self.name is not None:
            self.name = self.name.strip()
            if not self.name:
                raise ValueError("策略名称不能为空")
        if self.description is not None:
            self.description = self.description.strip() or None
        return self


class DeliveryStrategyStatusUpdate(BaseModel):
    status: Literal["ACTIVE", "PAUSED", "ARCHIVED"]


class DeliveryStrategyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    account_id: int
    decision_mode: str
    objective: str
    status: str
    rule_config: dict
    version: int
    description: str | None
    is_mock: bool
    created_at: datetime
    updated_at: datetime


class DeliveryStrategyProductCreate(BaseModel):
    account_product_id: int = Field(gt=0)
    priority: int = Field(default=100, ge=1, le=10000)
    target_roi: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=4)


class DeliveryStrategyProductUpdate(BaseModel):
    priority: int | None = Field(default=None, ge=1, le=10000)
    target_roi: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=4)
    status: Literal["ACTIVE", "INACTIVE"] | None = None

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要更新的字段")
        if "priority" in self.model_fields_set and self.priority is None:
            raise ValueError("priority 不能为 null")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status 不能为 null")
        return self


class DeliveryStrategyProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    strategy_id: int
    account_product_id: int
    product_id: int
    priority: int
    target_roi: Decimal | None
    status: str
    created_at: datetime
