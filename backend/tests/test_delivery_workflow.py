from decimal import Decimal

import pytest

from app.models import AccountProduct, Product
from app.models.delivery import DeliveryDecision, DeliveryStrategy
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
    decisions = workflow.list_decisions(db_session, task.id)
    assert len(decisions) == 1
    assert decisions[0].decision_source == "AI"
    assert decisions[0].status == "PENDING_REVIEW"


def test_ai_auto_decision_can_execute_once_and_is_idempotent(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    task = _create_task(db_session, strategy)
    decision = workflow.list_decisions(db_session, task.id)[0]
    assert decision.status == "APPROVED"

    execution = workflow.execute_decision(db_session, decision.id, "test-idempotency-0001")
    again = workflow.execute_decision(db_session, decision.id, "test-idempotency-0001")
    assert execution.id == again.id
    assert execution.status == "SUCCEEDED"
    assert execution.is_simulated is True
    assert task.status == "COMPLETED"
    assert decision.status == "EXECUTED"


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

    decision = workflow.create_human_decision(db_session, task.id, {
        "decision_type": "START", "recommendation": {"action": "START"},
        "reasoning": "人工确认",
    })
    assert decision.decision_source == "HUMAN"
    assert decision.status == "APPROVED"
    execution = workflow.execute_decision(db_session, decision.id, "test-idempotency-0003")
    assert execution.status == "SUCCEEDED"


def test_task_budget_cannot_exceed_strategy_daily_limit(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    with pytest.raises(workflow.WorkflowInvalid, match="不能超过策略预算上限"):
        workflow.create_task(db_session, {
            "strategy_id": strategy.id, "total_budget": Decimal("1200"),
            "daily_budget": Decimal("600"), "allocation_mode": "PRIORITY",
        })


def test_manual_allocations_cannot_exceed_total_budget(db_session, account):
    strategy, _ = _active_strategy(db_session, account, "AI_AUTO")
    task = workflow.create_task(db_session, {
        "strategy_id": strategy.id, "total_budget": Decimal("1000"),
        "daily_budget": Decimal("500"), "allocation_mode": "PRIORITY",
    })
    allocation = workflow.list_allocations(db_session, task.id)[0]
    with pytest.raises(workflow.WorkflowInvalid, match="不能超过任务总预算"):
        workflow.update_allocations(db_session, task.id, {
            "reason": "测试超额", "allocations": [{"allocation_id": allocation.id, "allocated_budget": 1200}],
        })
