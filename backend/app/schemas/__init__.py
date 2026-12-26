"""Domain-specific Pydantic schemas.

This package re-exports the public schema names that were previously defined in
app.schemas so existing API imports remain backwards compatible.
"""

from app.schemas.accounts import AccountOut
from app.schemas.alerts import AlertBatchUpdate
from app.schemas.plans import MockPlanUpdate, PlanOut
from app.schemas.rules import RuleCreate, RuleOut, RuleUpdate

__all__ = [
    "AccountOut",
    "AlertBatchUpdate",
    "MockPlanUpdate",
    "PlanOut",
    "RuleCreate",
    "RuleOut",
    "RuleUpdate",
]
