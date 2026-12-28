from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.accounts import AccountOut


class StoreCreate(BaseModel):
    platform: str = Field(default="QIANCHUAN", min_length=1, max_length=32)
    external_store_id: str = Field(min_length=1, max_length=96)
    store_name: str = Field(min_length=1, max_length=160)
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    is_mock: bool = True

    @field_validator("platform", mode="before")
    @classmethod
    def normalize_platform(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("external_store_id", "store_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value


class StoreUpdate(BaseModel):
    store_name: str | None = Field(default=None, min_length=1, max_length=160)
    status: Literal["ACTIVE", "INACTIVE"] | None = None

    @field_validator("store_name")
    @classmethod
    def strip_store_name(cls, value):
        value = value.strip() if value is not None else value
        if value == "":
            raise ValueError("店铺名称不能为空")
        return value

    @model_validator(mode="after")
    def validate_update_fields(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} 不能为 null")
        return self


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    external_store_id: str
    store_name: str
    status: str
    is_mock: bool
    login_account_id: int | None = None
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    platform: str = Field(default="QIANCHUAN", min_length=1, max_length=32)
    external_product_id: str = Field(min_length=1, max_length=96)
    product_name: str = Field(min_length=1, max_length=200)
    product_code: str | None = Field(default=None, max_length=96)
    category: str | None = Field(default=None, max_length=96)
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    cover_image_url: str | None = Field(default=None, max_length=512)
    is_mock: bool = True

    @field_validator("platform", mode="before")
    @classmethod
    def normalize_platform(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("external_product_id", "product_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("product_code", "category", "cover_image_url")
    @classmethod
    def strip_optional_text(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class ProductUpdate(BaseModel):
    product_name: str | None = Field(default=None, min_length=1, max_length=200)
    product_code: str | None = Field(default=None, max_length=96)
    category: str | None = Field(default=None, max_length=96)
    status: Literal["ACTIVE", "INACTIVE"] | None = None
    cover_image_url: str | None = Field(default=None, max_length=512)

    @field_validator("product_name", "product_code", "category", "cover_image_url")
    @classmethod
    def strip_text(cls, value):
        return value.strip() or None if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_update_fields(self):
        if "product_name" in self.model_fields_set and not self.product_name:
            raise ValueError("商品名称不能为空")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status 不能为 null")
        return self


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    external_product_id: str
    product_name: str
    product_code: str | None
    category: str | None
    status: str
    cover_image_url: str | None
    is_mock: bool
    created_at: datetime
    updated_at: datetime


class StoreProductCreate(BaseModel):
    external_listing_id: str | None = Field(default=None, max_length=96)
    listed_at: datetime | None = None


class StoreProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    product_id: int
    external_listing_id: str | None
    listing_status: str
    listed_at: datetime | None
    unlisted_at: datetime | None
    created_at: datetime


class StoreProductDetailOut(StoreProductOut):
    product: ProductOut


class AccountProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    product_id: int
    status: str
    first_promoted_at: datetime | None
    last_promoted_at: datetime | None
    created_at: datetime


class AccountProductDetailOut(AccountProductOut):
    account: AccountOut


class ProductStoreDetailOut(StoreProductOut):
    store: StoreOut


class ProductCostCreate(BaseModel):
    purchase_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    packaging_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    platform_commission_rate: Decimal = Field(default=Decimal("0.00000"), ge=0, le=1, max_digits=8, decimal_places=5)
    other_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    effective_from: datetime
    effective_to: datetime | None = None
    change_reason: str | None = Field(default=None, max_length=255)

    @field_validator("change_reason")
    @classmethod
    def strip_reason(cls, value):
        return value.strip() or None if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_effective_range(self):
        if self.effective_to is not None:
            start = self.effective_from
            end = self.effective_to
            if start.tzinfo is not None:
                start = start.astimezone(timezone.utc).replace(tzinfo=None)
            if end.tzinfo is not None:
                end = end.astimezone(timezone.utc).replace(tzinfo=None)
            if end <= start:
                raise ValueError("effective_to 必须晚于 effective_from")
        return self


class ProductCostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    version: int
    purchase_cost: Decimal
    packaging_cost: Decimal
    shipping_cost: Decimal
    platform_commission_rate: Decimal
    other_cost: Decimal
    effective_from: datetime
    effective_to: datetime | None
    change_reason: str | None
    created_at: datetime
