"""Public model exports.

Alembic imports this package to register every mapped table in Base.metadata.
Keep all domain model imports here.
"""

from app.models.accounts import AdvertiserAccount
from app.models.login_accounts import LoginAccountAdvertiserAccount, QianchuanLoginAccount
from app.models.alerts import AlertEvent
from app.models.metric_snapshots import MetricSnapshot
from app.models.operation_logs import OperationLog
from app.models.plans import AdPlan
from app.models.products import AccountProduct, Product, ProductCost, ProductMetricSnapshot, Store, StoreProduct
from app.models.rules import MonitorRule
from app.models.delivery import (
    DeliveryAccountConfig, DeliveryBudgetAdjustment, DeliveryBudgetAllocation, DeliveryBudgetPlan,
    DeliveryDecision, DeliveryExecutionRecord, DeliveryStrategy,
    DeliveryStrategyProduct, DeliveryTask, DeliveryTaskProduct,
)

__all__ = [
    "AdvertiserAccount",
    "QianchuanLoginAccount",
    "LoginAccountAdvertiserAccount",
    "AdPlan",
    "MetricSnapshot",
    "MonitorRule",
    "AlertEvent",
    "OperationLog",
    "Store",
    "Product",
    "StoreProduct",
    "AccountProduct",
    "ProductCost",
    "ProductMetricSnapshot",
    "DeliveryAccountConfig",
    "DeliveryStrategy",
    "DeliveryStrategyProduct",
    "DeliveryTask",
    "DeliveryTaskProduct",
    "DeliveryBudgetPlan",
    "DeliveryBudgetAllocation",
    "DeliveryBudgetAdjustment",
    "DeliveryDecision",
    "DeliveryExecutionRecord",
]
