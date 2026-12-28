from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Literal


class AccountCreate(BaseModel):
    account_id: str = Field(min_length=1, max_length=64)
    account_name: str = Field(min_length=1, max_length=128)
    platform: str = Field(default="QIANCHUAN", min_length=1, max_length=32)
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    is_mock: bool = True

    @field_validator("account_id", "account_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("platform", mode="before")
    @classmethod
    def normalize_platform(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class AccountUpdate(BaseModel):
    account_name: str | None = Field(default=None, min_length=1, max_length=128)
    status: Literal["ACTIVE", "INACTIVE"] | None = None

    @field_validator("account_name")
    @classmethod
    def strip_account_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要更新的字段")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("更新字段不能为 null")
        return self


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: str
    account_name: str
    platform: str
    status: str
    is_mock: bool


class LoginAccountCreate(BaseModel):
    platform: str = Field(default="QIANCHUAN", min_length=1, max_length=32)
    login_name: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    external_user_id: str | None = Field(default=None, max_length=96)
    remark: str | None = Field(default=None, max_length=255)
    is_mock: bool = True

    @field_validator("platform", mode="before")
    @classmethod
    def normalize_platform(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("login_name", "display_name")
    @classmethod
    def strip_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("external_user_id", "remark")
    @classmethod
    def strip_optional(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class LoginAccountUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    status: Literal["ACTIVE", "INACTIVE"] | None = None
    remark: str | None = Field(default=None, max_length=255)

    @field_validator("display_name", "remark")
    @classmethod
    def strip_text(cls, value):
        return value.strip() or None if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError("至少提供一个需要更新的字段")
        if any(getattr(self, field) is None for field in self.model_fields_set if field != "remark"):
            raise ValueError("更新字段不能为 null")
        return self


class LoginAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    login_name: str
    display_name: str
    external_user_id: str | None
    status: str
    authorization_status: str
    authorization_method: str
    authorized_at: datetime | None
    token_expires_at: datetime | None
    remark: str | None
    is_mock: bool


class LoginAccountStoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    login_account_id: int | None
    external_store_id: str
    store_name: str
    platform: str
    status: str
    is_mock: bool



class AvailableStoreOut(BaseModel):
    external_store_id: str
    store_name: str
    platform: str = "QIANCHUAN"
    status: str = "ACTIVE"
    is_mock: bool = True
    already_bound: bool = False
    bound_elsewhere: bool = False


class StoreBindRequest(BaseModel):
    external_store_id: str = Field(min_length=1, max_length=96)
    store_name: str = Field(min_length=1, max_length=160)

    @field_validator("external_store_id", "store_name")
    @classmethod
    def strip_store_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value
