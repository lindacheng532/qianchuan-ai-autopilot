from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    AccountProduct,
    DeliveryBudgetAdjustment,
    DeliveryBudgetAllocation,
    DeliveryBudgetPlan,
    DeliveryDecision,
    DeliveryExecutionRecord,
    DeliveryStrategy,
    DeliveryStrategyProduct,
    DeliveryTask,
    DeliveryTaskProduct,
    Product,
    ProductCost,
)


def test_delivery_models_register_all_tables():
    from app.db.base import Base

    expected = {
        "delivery_strategy",
        "delivery_strategy_product",
        "delivery_task",
        "delivery_task_product",
        "delivery_budget_plan",
        "delivery_budget_allocation",
        "delivery_budget_adjustment",
        "delivery_decision",
        "delivery_execution_record",
    }
    assert expected.issubset(set(Base.metadata.tables))


def test_delivery_records_can_be_persisted_with_snapshots(db_session, account):
    product = Product(
        platform="QIANCHUAN",
        external_product_id="DELIVERY-PRODUCT-001",
        product_name="投放测试商品",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(product)
    db_session.flush()

    account_product = AccountProduct(
        account_id=account.id,
        product_id=product.id,
        status="ACTIVE",
    )
    db_session.add(account_product)
    db_session.flush()

    cost = ProductCost(
        product_id=product.id,
        version=1,
        purchase_cost=Decimal("20.00"),
        packaging_cost=Decimal("1.00"),
        shipping_cost=Decimal("2.00"),
        platform_commission_rate=Decimal("0.05000"),
        other_cost=Decimal("0.00"),
        effective_from=datetime(2026, 1, 1),
    )
    db_session.add(cost)
    db_session.flush()

    strategy = DeliveryStrategy(
        name="测试投放策略",
        account_id=account.id,
        decision_mode="AI_ASSISTED",
        objective="ROI",
        status="ACTIVE",
        rule_config={"min_roi": 1.5},
        version=1,
        is_mock=True,
    )
    db_session.add(strategy)
    db_session.flush()

    strategy_product = DeliveryStrategyProduct(
        strategy_id=strategy.id,
        account_product_id=account_product.id,
        product_id=product.id,
        priority=1,
        target_roi=Decimal("2.0000"),
    )
    db_session.add(strategy_product)
    db_session.flush()

    task = DeliveryTask(
        task_no="DT-TEST-0001",
        strategy_id=strategy.id,
        account_id=account.id,
        strategy_version=1,
        decision_mode="AI_ASSISTED",
        objective="ROI",
        strategy_snapshot={"name": "测试投放策略", "version": 1},
        status="PENDING",
        is_mock=True,
    )
    db_session.add(task)
    db_session.flush()

    task_product = DeliveryTaskProduct(
        task_id=task.id,
        strategy_product_id=strategy_product.id,
        account_product_id=account_product.id,
        product_id=product.id,
        product_name_snapshot="投放测试商品",
        priority=1,
        target_roi=Decimal("2.0000"),
        cost_version_id=cost.id,
        cost_snapshot={"purchase_cost": "20.00", "version": 1},
    )
    db_session.add(task_product)
    db_session.flush()

    budget = DeliveryBudgetPlan(
        task_id=task.id,
        total_budget=Decimal("1000.00"),
        daily_budget=Decimal("200.00"),
        allocation_mode="MANUAL",
        status="DRAFT",
    )
    db_session.add(budget)
    db_session.flush()

    allocation = DeliveryBudgetAllocation(
        budget_plan_id=budget.id,
        task_product_id=task_product.id,
        allocated_budget=Decimal("1000.00"),
        spent_amount=Decimal("0.00"),
    )
    db_session.add(allocation)
    db_session.flush()

    adjustment = DeliveryBudgetAdjustment(
        budget_plan_id=budget.id,
        allocation_id=allocation.id,
        adjustment_scope="PRODUCT",
        previous_amount=Decimal("1000.00"),
        new_amount=Decimal("800.00"),
        reason="测试预算调整",
        operator_type="HUMAN",
    )
    decision = DeliveryDecision(
        task_id=task.id,
        decision_type="BUDGET_ADJUSTMENT",
        decision_source="AI",
        status="PENDING_REVIEW",
        recommendation={"allocation_id": allocation.id, "new_budget": "800.00"},
        reasoning="模拟测试建议",
        metrics_snapshot={"roi": "1.20"},
    )
    db_session.add_all([adjustment, decision])
    db_session.flush()

    execution = DeliveryExecutionRecord(
        execution_no="DE-TEST-0001",
        idempotency_key="delivery-test-idempotency-0001",
        task_id=task.id,
        decision_id=decision.id,
        execution_type="BUDGET_ADJUSTMENT",
        status="SUCCEEDED",
        request_snapshot={"new_budget": "800.00"},
        result_snapshot={"simulated": True},
        is_simulated=True,
    )
    db_session.add(execution)
    db_session.commit()

    assert task.id is not None
    assert task_product.cost_version_id == cost.id
    assert execution.is_simulated is True


def test_delivery_execution_idempotency_key_is_unique(db_session, account):
    strategy = DeliveryStrategy(
        name="幂等测试策略",
        account_id=account.id,
        decision_mode="MANUAL",
        objective="GMV",
        status="ACTIVE",
        rule_config={},
        version=1,
    )
    db_session.add(strategy)
    db_session.flush()

    task = DeliveryTask(
        task_no="DT-IDEMPOTENCY-0001",
        strategy_id=strategy.id,
        account_id=account.id,
        strategy_version=1,
        decision_mode="MANUAL",
        objective="GMV",
        strategy_snapshot={},
        status="PENDING",
    )
    db_session.add(task)
    db_session.flush()

    decision = DeliveryDecision(
        task_id=task.id,
        decision_type="MANUAL_PLAN",
        decision_source="HUMAN",
        status="APPROVED",
        recommendation={},
        metrics_snapshot={},
    )
    db_session.add(decision)
    db_session.flush()

    def execution(execution_no):
        return DeliveryExecutionRecord(
            execution_no=execution_no,
            idempotency_key="same-idempotency-key",
            task_id=task.id,
            decision_id=decision.id,
            execution_type="MANUAL_PLAN",
            request_snapshot={},
            result_snapshot={},
            is_simulated=True,
        )

    db_session.add(execution("DE-IDEMPOTENCY-0001"))
    db_session.commit()
    db_session.add(execution("DE-IDEMPOTENCY-0002"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
