from decimal import Decimal
from datetime import datetime
from app.core.time import utc_now

import pytest

from app.models import AccountProduct, AdPlan, Product, ProductCost
from app.models.delivery import (
    DeliveryBudgetAllocation, DeliveryBudgetPlan, DeliveryDecision,
    DeliveryExecutionRecord, DeliveryStrategy, DeliveryStrategyProduct,
    DeliveryTask, DeliveryTaskProduct,
)
from app.services import delivery_strategy
from app.services import delivery_workflow as workflow


def _active_strategy(db_session, account, mode="AI_ASSISTED"):
    product = Product(
        platform="QIANCHUAN", external_product_id=f"wf-{mode}",
        product_name="工作流测试商品", status="ACTIVE", is_mock=True,
    )
    db_session.add(product)
    db_session.flush()
    link = AccountProduct(account_id=account.id, product_id=product.id, status="ACTIVE")
    db_session.add(link)
    db_session.flush()
    db_session.add(ProductCost(
        product_id=product.id, version=1, purchase_cost=Decimal("20.00"),
        packaging_cost=Decimal("2.00"), shipping_cost=Decimal("3.00"),
        platform_commission_rate=Decimal("0.05"), other_cost=Decimal("1.00"),
        effective_from=utc_now(), effective_to=None,
    ))
    db_session.flush()
    strategy = delivery_strategy.create_strategy(db_session, {
        "name": f"{mode} 策略", "account_id": account.id,
        "decision_mode": mode, "objective": "ROI",
        "description": None, "rule_config": {"daily_budget": 500, "target_roi": 3},
    })
    delivery_strategy.add_strategy_product(db_session, strategy.id, {
        "account_product_id": link.id, "priority": 10, "target_roi": None,
    })
    delivery_strategy.change_strategy_status(db_session, strategy.id, "ACTIVE")
    return strategy, product


def _create_task(db_session, strategy):
    return workflow.create_task(db_session, {
        "strategy_id": strategy.id, "total_budget": Decimal("1000.00"),
        "daily_budget": Decimal("500.00"), "allocation_mode": "PRIORITY",
    })


def test_create_task_snapshots_strategy_and_cost_and_generates_assisted_decision(db_session, account):
    strategy, product = _active_strategy(db_session, account, "AI_ASSISTED")
    task = _create_task(db_session, strategy)

    assert task.status == "PENDING"
    assert task.strategy_version == strategy.version
    assert task.strategy_snapshot["name"] == strategy.name
    assert task.strategy_snapshot["products"][0]["product_name"] == product.product_name
    assert task.strategy_snapshot["products"][0]["cost_snapshot"]["version"] == 1
    task_product = workflow.list_task_products(db_session, task.id)[0]
    assert task_product.cost_snapshot["purchase_cost"] == "20.00"
    decisions = workflow.list_decisions(db_session, task.id)
    assert len(decisions) == 1
    assert decisions[0].decision_source == "AI"
    assert decisions[0].status == "PENDING_REVIEW"


def test_ai_auto_decision_can_execute_once_and_is_idempotent(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    task = _create_task(db_session, strategy)
    decision = workflow.list_decisions(db_session, task.id)[0]
    assert decision.status == "EXECUTED"
    assert task.status == "COMPLETED"
    execution = workflow.list_executions(db_session, task.id)[0]
    again = workflow.execute_decision(db_session, decision.id, f"auto-task-{task.id}")
    assert execution.id == again.id
    assert execution.status == "SUCCEEDED"
    assert execution.is_simulated is True
    generated = db_session.query(AdPlan).filter_by(delivery_execution_id=execution.id).all()
    assert len(generated) == 1
    assert generated[0].product_id is not None
    assert generated[0].daily_budget == Decimal("500.00")
    assert generated[0].is_mock is True
    assert generated[0].status == "RUNNING"
    assert generated[0].plan_id.startswith("MOCK-")
    assert len(execution.result_snapshot["generated_plans"]) == 1


def test_assisted_decision_requires_review_and_rejection_cancels_task(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    task = _create_task(db_session, strategy)
    decision = workflow.list_decisions(db_session, task.id)[0]

    workflow.review_decision(db_session, decision.id, {"approved": False, "comment": "预算不合理"})
    assert decision.status == "REJECTED"
    assert task.status == "CANCELLED"
    with pytest.raises(workflow.WorkflowInvalid):
        workflow.execute_decision(db_session, decision.id, "test-idempotency-0002")


def test_manual_mode_requires_human_decision(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "MANUAL")
    task = _create_task(db_session, strategy)
    assert workflow.list_decisions(db_session, task.id) == []

    plan_before = workflow.get_budget_plan(db_session, task.id)
    budget_before = (plan_before.total_budget, plan_before.daily_budget)
    decision = workflow.create_human_decision(db_session, task.id, {
        "reasoning": "人工确认当前预算计划和商品分配符合投放要求",
    })
    assert decision.decision_source == "HUMAN"
    assert decision.decision_type == "START"
    assert decision.status == "APPROVED"
    assert decision.recommendation["total_budget"] == "1000.00"
    assert decision.recommendation["daily_budget"] == "500.00"
    assert len(decision.recommendation["product_allocations"]) == 1
    assert (plan_before.total_budget, plan_before.daily_budget) == budget_before
    execution = workflow.execute_decision(db_session, decision.id, "test-idempotency-0003")
    assert execution.status == "SUCCEEDED"
    generated = db_session.query(AdPlan).filter_by(delivery_execution_id=execution.id).all()
    assert len(generated) == 1
    assert generated[0].delivery_task_id == task.id
    assert generated[0].daily_budget == Decimal("500.00")


def test_task_daily_budget_defaults_from_strategy_and_can_be_adjusted_within_account_limit(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    task = workflow.create_task(db_session, {
        "strategy_id": strategy.id, "total_budget": Decimal("1200"),
        "allocation_mode": "PRIORITY",
    })
    assert workflow.get_budget_plan(db_session, task.id).daily_budget == Decimal("500.00")

    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    adjusted_task = workflow.create_task(db_session, {
        "strategy_id": strategy.id, "total_budget": Decimal("1200"),
        "daily_budget": Decimal("600"), "allocation_mode": "PRIORITY",
    })
    assert workflow.get_budget_plan(db_session, adjusted_task.id).daily_budget == Decimal("600.00")


def test_manual_allocations_cannot_exceed_total_budget(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    task = workflow.create_task(db_session, {
        "strategy_id": strategy.id, "total_budget": Decimal("1000"),
        "daily_budget": Decimal("500"), "allocation_mode": "PRIORITY",
    })
    allocation = workflow.list_allocations(db_session, task.id)[0]
    with pytest.raises(workflow.WorkflowInvalid, match="不能超过任务总预算"):
        workflow.update_allocations(db_session, task.id, {
            "reason": "测试超额", "allocations": [{"allocation_id": allocation.id, "allocated_budget": 1200}],
        })



def test_budget_plan_adjustment_records_audit_and_respects_account_limit(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    task = _create_task(db_session, strategy)
    plan = workflow.update_budget_plan(db_session, task.id, {
        "total_budget": Decimal("1200.00"),
        "daily_budget": Decimal("450.00"),
        "reason": "根据预算计划调整",
    })
    assert plan.total_budget == Decimal("1200.00")
    assert plan.daily_budget == Decimal("450.00")
    from app.models.delivery import DeliveryBudgetAdjustment
    adjustments = db_session.query(DeliveryBudgetAdjustment).filter_by(
        budget_plan_id=plan.id, adjustment_scope="PLAN"
    ).all()
    assert len(adjustments) == 2

    updated = workflow.update_budget_plan(db_session, task.id, {
        "daily_budget": Decimal("600.00"), "reason": "调整每日预算",
    })
    assert updated.daily_budget == Decimal("600.00")



def test_account_budget_guardrails_reject_task_over_account_limit(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    config = workflow.get_account_config(db_session, account.id)
    config.daily_budget_limit = Decimal("300.00")
    with pytest.raises(workflow.WorkflowInvalid, match="超过账户上限"):
        _create_task(db_session, strategy)


def test_account_roi_floor_cannot_be_overridden_by_product(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    config = workflow.get_account_config(db_session, account.id)
    config.min_roi = Decimal("2.0000")
    product_link = db_session.query(DeliveryStrategyProduct).filter_by(strategy_id=strategy.id).one()
    product_link.target_roi = Decimal("1.5000")
    with pytest.raises(workflow.WorkflowInvalid, match="不能低于账户风险底线"):
        _create_task(db_session, strategy)


def test_account_config_updates_are_persisted(db_session, account):
    config = workflow.update_account_config(db_session, account.id, {
        "daily_budget_limit": Decimal("8000.00"),
        "default_decision_mode": "AI_AUTO",
        "risk_config": {"pause_on_low_roi": True},
    })
    assert config.daily_budget_limit == Decimal("8000.00")
    assert config.default_decision_mode == "AI_AUTO"
    assert config.risk_config["pause_on_low_roi"] is True

    with pytest.raises(workflow.WorkflowInvalid, match="不能高于账户总预算上限"):
        workflow.update_account_config(db_session, account.id, {
            "daily_budget_limit": Decimal("60000.00"),
        })



def test_delete_pending_task_removes_task_and_dependent_records(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_ASSISTED")
    task = _create_task(db_session, strategy)
    task_id = task.id

    assert db_session.query(DeliveryTaskProduct).filter_by(task_id=task_id).count() == 1
    assert db_session.query(DeliveryBudgetPlan).filter_by(task_id=task_id).count() == 1
    assert db_session.query(DeliveryDecision).filter_by(task_id=task_id).count() == 1

    workflow.delete_task(db_session, task_id)

    assert db_session.get(DeliveryTask, task_id) is None
    assert db_session.query(DeliveryTaskProduct).filter_by(task_id=task_id).count() == 0
    assert db_session.query(DeliveryBudgetPlan).filter_by(task_id=task_id).count() == 0
    assert db_session.query(DeliveryDecision).filter_by(task_id=task_id).count() == 0
    assert db_session.query(DeliveryBudgetAllocation).count() == 0
    assert db_session.query(DeliveryExecutionRecord).count() == 0


def test_delete_task_with_execution_history_is_rejected(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    task = _create_task(db_session, strategy)

    assert task.status == "COMPLETED"
    with pytest.raises(workflow.WorkflowInvalid, match="只有草稿、待处理或已取消"):
        workflow.delete_task(db_session, task.id)

    assert db_session.get(DeliveryTask, task.id) is not None
    assert db_session.query(DeliveryExecutionRecord).filter_by(task_id=task.id).count() == 1
