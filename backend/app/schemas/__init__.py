"""Domain-specific Pydantic schemas.

This package re-exports the public schema names used across the application.
"""

from app.schemas.accounts import AccountOut
from app.schemas.alerts import AlertBatchUpdate
from app.schemas.plans import MockPlanUpdate, PlanOut
from app.schemas.products import (
    AccountProductDetailOut,
    AccountProductOut,
    ProductCostCreate,
    ProductCostOut,
    ProductCreate,
    ProductOut,
    ProductStoreDetailOut,
    ProductUpdate,
    StoreCreate,
    StoreOut,
    StoreProductCreate,
    StoreProductDetailOut,
    StoreProductOut,
    StoreUpdate,
)
from app.schemas.rules import RuleCreate, RuleOut, RuleUpdate

__all__ = [
    "AccountOut",
    "AlertBatchUpdate",
    "MockPlanUpdate",
    "PlanOut",
    "RuleCreate",
    "RuleOut",
    "RuleUpdate",
    "StoreCreate",
    "StoreUpdate",
    "StoreOut",
    "ProductCreate",
    "ProductUpdate",
    "ProductOut",
    "StoreProductCreate",
    "StoreProductOut",
    "StoreProductDetailOut",
    "ProductStoreDetailOut",
    "AccountProductOut",
    "AccountProductDetailOut",
    "ProductCostCreate",
    "ProductCostOut",
]
