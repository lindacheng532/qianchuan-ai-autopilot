from app import models
from app.db.base import Base
from app.models.entities import (
    AdPlan,
    AdvertiserAccount,
    AlertEvent,
    MetricSnapshot,
    MonitorRule,
    OperationLog,
)
from app.schemas import (
    AccountOut,
    AlertBatchUpdate,
    MockPlanUpdate,
    PlanOut,
    RuleCreate,
    RuleOut,
    RuleUpdate,
)
from app.schemas.accounts import AccountOut as DomainAccountOut
from app.schemas.alerts import AlertBatchUpdate as DomainAlertBatchUpdate
from app.schemas.plans import MockPlanUpdate as DomainMockPlanUpdate
from app.schemas.plans import PlanOut as DomainPlanOut
from app.schemas.rules import RuleCreate as DomainRuleCreate
from app.schemas.rules import RuleOut as DomainRuleOut
from app.schemas.rules import RuleUpdate as DomainRuleUpdate


def test_model_package_registers_all_domain_tables():
    expected_tables = {
        "advertiser_account",
        "ad_plan",
        "metric_snapshot",
        "monitor_rule",
        "alert_event",
        "operation_log",
    }

    assert expected_tables.issubset(Base.metadata.tables.keys())
    assert models.AdvertiserAccount is AdvertiserAccount
    assert models.AdPlan is AdPlan
    assert models.MetricSnapshot is MetricSnapshot
    assert models.MonitorRule is MonitorRule
    assert models.AlertEvent is AlertEvent
    assert models.OperationLog is OperationLog


def test_schema_package_preserves_legacy_public_imports():
    assert AccountOut is DomainAccountOut
    assert AlertBatchUpdate is DomainAlertBatchUpdate
    assert MockPlanUpdate is DomainMockPlanUpdate
    assert PlanOut is DomainPlanOut
    assert RuleCreate is DomainRuleCreate
    assert RuleOut is DomainRuleOut
    assert RuleUpdate is DomainRuleUpdate
