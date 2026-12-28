"""Mock-only delivery workflow: tasks, budgets, decisions and execution."""
from datetime import datetime
from app.core.time import utc_now
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AccountProduct, AdPlan, AdvertiserAccount, Product, ProductCost
from app.models.delivery import (
    DeliveryAccountConfig, DeliveryBudgetAdjustment, DeliveryBudgetAllocation, DeliveryBudgetPlan,
    DeliveryDecision, DeliveryExecutionRecord, DeliveryStrategy,
    DeliveryStrategyProduct, DeliveryTask, DeliveryTaskProduct,
)


class DeliveryWorkflowError(Exception):
    status_code = 400


class WorkflowNotFound(DeliveryWorkflowError):
    status_code = 404


class WorkflowConflict(DeliveryWorkflowError):
    status_code = 409


class WorkflowInvalid(DeliveryWorkflowError):
    status_code = 422


def get_account_config(db: Session, account_id: int, create: bool = True) -> DeliveryAccountConfig:
    account = db.get(AdvertiserAccount, account_id)
    if account is None:
        raise WorkflowNotFound("广告账户不存在")
    row = db.scalar(select(DeliveryAccountConfig).where(DeliveryAccountConfig.account_id == account_id))
    if row is None and create:
        row = DeliveryAccountConfig(account_id=account_id, risk_config={}, is_mock=True)
        db.add(row)
        db.flush()
    if row is None:
        raise WorkflowNotFound("广告账户投放配置不存在")
    return row


def update_account_config(db: Session, account_id: int, values: dict) -> DeliveryAccountConfig:
    row = get_account_config(db, account_id)
    for key, value in values.items():
        setattr(row, key, value)
    if row.daily_budget_limit > row.total_budget_limit:
        raise WorkflowInvalid("账户每日预算上限不能高于账户总预算上限")
    if row.product_budget_limit > row.total_budget_limit:
        raise WorkflowInvalid("单商品预算上限不能高于账户总预算上限")
    db.flush()
    return row


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def list_tasks(db: Session, account_id: int | None = None):
    query = select(DeliveryTask).order_by(DeliveryTask.id.desc())
    if account_id is not None:
        query = query.where(DeliveryTask.account_id == account_id)
    return list(db.scalars(query.limit(200)).all())


def get_task(db: Session, task_id: int) -> DeliveryTask:
    row = db.get(DeliveryTask, task_id)
    if row is None:
        raise WorkflowNotFound("投放任务不存在")
    return row


def delete_task(db: Session, task_id: int) -> None:
    task = get_task(db, task_id)
    if task.status not in {"DRAFT", "PENDING", "CANCELLED"}:
        raise WorkflowInvalid("只有草稿、待处理或已取消的任务可以删除")
    has_execution = db.scalar(
        select(DeliveryExecutionRecord.id)
        .where(DeliveryExecutionRecord.task_id == task_id)
        .limit(1)
    )
    if has_execution is not None:
        raise WorkflowConflict("任务已有执行记录，不能删除；请保留任务及执行审计记录")

    plan_ids = select(DeliveryBudgetPlan.id).where(DeliveryBudgetPlan.task_id == task_id)
    db.execute(delete(DeliveryBudgetAdjustment).where(
        DeliveryBudgetAdjustment.budget_plan_id.in_(plan_ids)
    ))
    db.execute(delete(DeliveryBudgetAllocation).where(
        DeliveryBudgetAllocation.budget_plan_id.in_(plan_ids)
    ))
    db.execute(delete(DeliveryDecision).where(DeliveryDecision.task_id == task_id))
    db.execute(delete(DeliveryBudgetPlan).where(DeliveryBudgetPlan.task_id == task_id))
    db.execute(delete(DeliveryTaskProduct).where(DeliveryTaskProduct.task_id == task_id))
    db.delete(task)
    db.flush()


def list_task_products(db: Session, task_id: int):
    get_task(db, task_id)
    return list(db.scalars(
        select(DeliveryTaskProduct).where(DeliveryTaskProduct.task_id == task_id)
        .order_by(DeliveryTaskProduct.priority, DeliveryTaskProduct.id)
    ).all())


def create_task(db: Session, values: dict) -> DeliveryTask:
    strategy = db.get(DeliveryStrategy, values["strategy_id"])
    if strategy is None:
        raise WorkflowNotFound("投放策略不存在")
    if strategy.status != "ACTIVE":
        raise WorkflowInvalid("只有启用状态的策略可以创建投放任务")
    if strategy.is_mock is not True:
        raise WorkflowInvalid("当前阶段仅允许创建模拟投放任务")

    configured_daily = _money(strategy.rule_config.get("daily_budget", 0))
    if configured_daily <= 0:
        raise WorkflowInvalid("策略尚未配置有效的每日预算")
    daily_value = values.get("daily_budget")
    daily = _money(daily_value if daily_value is not None else configured_daily)
    total = _money(values["total_budget"])
    account_config = get_account_config(db, strategy.account_id)
    if daily > account_config.daily_budget_limit:
        raise WorkflowInvalid(f"任务每日预算超过账户上限 ¥{account_config.daily_budget_limit}")
    if total > account_config.total_budget_limit:
        raise WorkflowInvalid(f"任务总预算超过账户上限 ¥{account_config.total_budget_limit}")
    if total < daily:
        raise WorkflowInvalid("任务总预算不能低于每日预算")

    links = db.execute(
        select(DeliveryStrategyProduct, AccountProduct, Product)
        .join(AccountProduct, AccountProduct.id == DeliveryStrategyProduct.account_product_id)
        .join(Product, Product.id == DeliveryStrategyProduct.product_id)
        .where(
            DeliveryStrategyProduct.strategy_id == strategy.id,
            DeliveryStrategyProduct.status == "ACTIVE",
            AccountProduct.status == "ACTIVE",
            Product.status == "ACTIVE",
        )
        .order_by(DeliveryStrategyProduct.priority, DeliveryStrategyProduct.id)
    ).all()
    if not links:
        raise WorkflowInvalid("策略没有有效商品，无法创建任务")
    if len(links) > account_config.max_active_products:
        raise WorkflowInvalid(f"有效商品数量超过账户上限 {account_config.max_active_products}")
    min_roi = _money(account_config.min_roi)
    strategy_roi = strategy.rule_config.get("target_roi")
    if strategy_roi is not None and _money(strategy_roi) < min_roi:
        raise WorkflowInvalid(f"策略目标 ROI 不能低于账户风险底线 {min_roi}")

    snapshot = {
        "strategy_id": strategy.id, "name": strategy.name,
        "version": strategy.version, "decision_mode": strategy.decision_mode,
        "objective": strategy.objective, "rule_config": dict(strategy.rule_config or {}),
        "products": [],
        "account_guardrails": {
            "daily_budget_limit": str(account_config.daily_budget_limit),
            "total_budget_limit": str(account_config.total_budget_limit),
            "product_budget_limit": str(account_config.product_budget_limit),
            "min_roi": str(account_config.min_roi),
            "max_active_products": account_config.max_active_products,
        },
    }
    task = DeliveryTask(
        task_no=f"DT-{utc_now():%Y%m%d%H%M%S}-{uuid4().hex[:6].upper()}",
        strategy_id=strategy.id, account_id=strategy.account_id,
        strategy_version=strategy.version, decision_mode=strategy.decision_mode,
        objective=strategy.objective, strategy_snapshot=snapshot,
        status="PENDING", is_mock=True,
    )
    db.add(task)
    db.flush()

    task_products = []
    for strategy_product, link, product in links:
        effective_roi = strategy_product.target_roi if strategy_product.target_roi is not None else strategy_roi
        if effective_roi is not None and _money(effective_roi) < min_roi:
            raise WorkflowInvalid(f"商品 {product.product_name} 的目标 ROI 不能低于账户风险底线 {min_roi}")
        cost = db.scalar(
            select(ProductCost).where(
                ProductCost.product_id == product.id,
                ProductCost.effective_to.is_(None),
            ).order_by(ProductCost.version.desc()).limit(1)
        )
        cost_snapshot = {}
        cost_version_id = None
        if cost is not None:
            cost_version_id = cost.id
            cost_snapshot = {
                "version": cost.version,
                "purchase_cost": str(cost.purchase_cost),
                "packaging_cost": str(cost.packaging_cost),
                "shipping_cost": str(cost.shipping_cost),
                "platform_commission_rate": str(cost.platform_commission_rate),
                "other_cost": str(cost.other_cost),
            }
        task_product = DeliveryTaskProduct(
            task_id=task.id, strategy_product_id=strategy_product.id,
            account_product_id=link.id, product_id=product.id,
            product_name_snapshot=product.product_name,
            priority=strategy_product.priority, target_roi=strategy_product.target_roi
            if strategy_product.target_roi is not None else None,
            cost_version_id=cost_version_id, cost_snapshot=cost_snapshot, status="ACTIVE",
        )
        db.add(task_product)
        task_products.append((task_product, strategy_product.priority))
        snapshot["products"].append({
            "product_id": product.id, "product_name": product.product_name,
            "priority": strategy_product.priority,
            "target_roi": str(strategy_product.target_roi) if strategy_product.target_roi is not None else None,
            "cost_snapshot": cost_snapshot,
        })
    task.strategy_snapshot = snapshot
    db.flush()

    plan = DeliveryBudgetPlan(
        task_id=task.id, total_budget=total, daily_budget=daily,
        allocation_mode=values.get("allocation_mode", "PRIORITY"), status="DRAFT",
    )
    db.add(plan)
    db.flush()

    if plan.allocation_mode == "MANUAL":
        allocations = [Decimal("0.00")] * len(task_products)
    else:
        if plan.allocation_mode == "AI_OPTIMIZED":
            # Rule-based mock optimizer: favor products with stronger target ROI,
            # while preserving the configured priority ordering.
            weights = [
                Decimal(str(task_product.target_roi or strategy_roi or 1))
                / Decimal(max(1, priority))
                for task_product, priority in task_products
            ]
        else:
            weights = [Decimal(1) / Decimal(max(1, priority)) for _, priority in task_products]
        weight_total = sum(weights)
        allocations = [(total * weight / weight_total).quantize(Decimal("0.01")) for weight in weights]
        if allocations:
            allocations[0] += total - sum(allocations)
    for (task_product, _), amount in zip(task_products, allocations):
        if amount > account_config.product_budget_limit:
            raise WorkflowInvalid(f"单商品预算超过账户上限 ¥{account_config.product_budget_limit}")
        db.add(DeliveryBudgetAllocation(
            budget_plan_id=plan.id, task_product_id=task_product.id,
            allocated_budget=amount, spent_amount=Decimal("0.00"),
        ))

    decision = None
    if strategy.decision_mode in {"AI_AUTO", "AI_ASSISTED"}:
        status = "APPROVED" if strategy.decision_mode == "AI_AUTO" else "PENDING_REVIEW"
        allocation_snapshot = [
            {
                "task_product_id": task_product.id,
                "product_name": task_product.product_name_snapshot,
                "allocated_budget": str(amount),
            }
            for (task_product, _), amount in zip(task_products, allocations)
        ]
        decision = DeliveryDecision(
            task_id=task.id, decision_type="START", decision_source="AI",
            status=status,
            recommendation={
                "action": "START", "daily_budget": str(daily),
                "total_budget": str(total), "allocation_mode": plan.allocation_mode,
                "product_count": len(task_products),
                "product_allocations": allocation_snapshot,
            },
            reasoning="基于策略配置、有效商品和预算边界生成的规则型模拟建议。",
            metrics_snapshot={"is_mock": True, "strategy_version": strategy.version},
        )
        db.add(decision)
    db.flush()
    if strategy.decision_mode == "AI_AUTO" and decision is not None:
        execute_decision(db, decision.id, f"auto-task-{task.id}")
    return task


def get_budget_plan(db: Session, task_id: int):
    get_task(db, task_id)
    plan = db.scalar(select(DeliveryBudgetPlan).where(DeliveryBudgetPlan.task_id == task_id))
    if plan is None:
        raise WorkflowNotFound("任务预算计划不存在")
    return plan


def update_budget_plan(db: Session, task_id: int, values: dict):
    task = get_task(db, task_id)
    plan = get_budget_plan(db, task_id)
    if task.status not in {"PENDING", "DRAFT"} or plan.status not in {"DRAFT", "PAUSED"}:
        raise WorkflowInvalid("任务开始执行后不能调整预算计划")
    strategy = db.get(DeliveryStrategy, task.strategy_id)
    if strategy is None:
        raise WorkflowNotFound("关联策略不存在")
    account_config = get_account_config(db, task.account_id)
    new_total = _money(values.get("total_budget", plan.total_budget))
    new_daily = _money(values.get("daily_budget", plan.daily_budget))
    if new_daily > account_config.daily_budget_limit:
        raise WorkflowInvalid(f"每日预算超过账户上限 ¥{account_config.daily_budget_limit}")
    if new_total > account_config.total_budget_limit:
        raise WorkflowInvalid(f"任务总预算超过账户上限 ¥{account_config.total_budget_limit}")
    if new_total < new_daily:
        raise WorkflowInvalid("任务总预算不能低于每日预算")
    allocated = sum(
        (row.allocated_budget for row in db.scalars(
            select(DeliveryBudgetAllocation).where(DeliveryBudgetAllocation.budget_plan_id == plan.id)
        ).all()),
        Decimal("0.00"),
    )
    if new_total < allocated:
        raise WorkflowInvalid("任务总预算不能低于当前商品预算分配总额")
    reason = values["reason"]
    if new_total != plan.total_budget:
        db.add(DeliveryBudgetAdjustment(
            budget_plan_id=plan.id, allocation_id=None, adjustment_scope="PLAN",
            previous_amount=plan.total_budget, new_amount=new_total,
            reason=f"总预算调整：{reason}", operator_type="HUMAN",
        ))
        plan.total_budget = new_total
    if new_daily != plan.daily_budget:
        db.add(DeliveryBudgetAdjustment(
            budget_plan_id=plan.id, allocation_id=None, adjustment_scope="PLAN",
            previous_amount=plan.daily_budget, new_amount=new_daily,
            reason=f"每日预算调整：{reason}", operator_type="HUMAN",
        ))
        plan.daily_budget = new_daily
    db.flush()
    return plan


def list_budget_adjustments(db: Session, task_id: int):
    plan = get_budget_plan(db, task_id)
    return list(db.scalars(
        select(DeliveryBudgetAdjustment)
        .where(DeliveryBudgetAdjustment.budget_plan_id == plan.id)
        .order_by(DeliveryBudgetAdjustment.id.desc())
    ).all())


def list_allocations(db: Session, task_id: int):
    plan = get_budget_plan(db, task_id)
    return list(db.scalars(
        select(DeliveryBudgetAllocation).where(DeliveryBudgetAllocation.budget_plan_id == plan.id)
        .order_by(DeliveryBudgetAllocation.id)
    ).all())


def update_allocations(db: Session, task_id: int, values: dict):
    task = get_task(db, task_id)
    plan = get_budget_plan(db, task_id)
    if task.status not in {"PENDING", "DRAFT"} or plan.status not in {"DRAFT", "PAUSED"}:
        raise WorkflowInvalid("任务开始执行后不能修改预算分配")
    current = {row.id: row for row in db.scalars(
        select(DeliveryBudgetAllocation).where(DeliveryBudgetAllocation.budget_plan_id == plan.id)
    ).all()}
    updates = values["allocations"]
    seen = set()
    total = Decimal("0.00")
    for item in updates:
        allocation_id = int(item["allocation_id"])
        if allocation_id in seen or allocation_id not in current:
            raise WorkflowInvalid("预算分配项无效或重复")
        seen.add(allocation_id)
        amount = _money(item["allocated_budget"])
        if amount > get_account_config(db, task.account_id).product_budget_limit:
            raise WorkflowInvalid("单商品预算超过账户上限")
        if amount < 0:
            raise WorkflowInvalid("商品预算不能为负数")
        total += amount
    if seen != set(current):
        raise WorkflowInvalid("请提交全部商品的预算分配，不能遗漏商品")
    if total > plan.total_budget:
        raise WorkflowInvalid("商品预算分配总额不能超过任务总预算")
    for item in updates:
        row = current[int(item["allocation_id"])]
        new_amount = _money(item["allocated_budget"])
        if new_amount != row.allocated_budget:
            db.add(DeliveryBudgetAdjustment(
                budget_plan_id=plan.id, allocation_id=row.id,
                adjustment_scope="PRODUCT", previous_amount=row.allocated_budget,
                new_amount=new_amount, reason=values["reason"],
                operator_type="HUMAN",
            ))
            row.allocated_budget = new_amount
    plan.allocation_mode = "MANUAL"
    db.flush()
    return list_allocations(db, task_id)


def list_decisions(db: Session, task_id: int):
    get_task(db, task_id)
    return list(db.scalars(
        select(DeliveryDecision).where(DeliveryDecision.task_id == task_id)
        .order_by(DeliveryDecision.id.desc())
    ).all())


def create_human_decision(db: Session, task_id: int, values: dict):
    task = get_task(db, task_id)
    if task.decision_mode != "MANUAL":
        raise WorkflowInvalid("只有人工决策模式允许创建人工决策")
    if task.status not in {"PENDING", "DRAFT"}:
        raise WorkflowInvalid("当前任务状态不允许新增决策")
    if db.scalar(select(DeliveryDecision).where(DeliveryDecision.task_id == task_id)) is not None:
        raise WorkflowConflict("该任务已有决策记录，不能重复制定人工决策")

    # A human decision confirms the existing task plan; it must not create
    # a second budget-editing entry point.
    plan = get_budget_plan(db, task_id)
    strategy = db.get(DeliveryStrategy, task.strategy_id)
    if strategy is None:
        raise WorkflowNotFound("关联策略不存在")
    account_config = get_account_config(db, task.account_id)
    total = _money(plan.total_budget)
    daily = _money(plan.daily_budget)
    if total > account_config.total_budget_limit:
        raise WorkflowInvalid("任务总预算超过账户上限")
    if daily > account_config.daily_budget_limit:
        raise WorkflowInvalid("任务每日预算超过账户上限")
    if total < daily:
        raise WorkflowInvalid("任务总预算不能低于每日预算")

    allocations = list_allocations(db, task_id)
    allocated = sum((item.allocated_budget for item in allocations), Decimal("0.00"))
    if allocated > total:
        raise WorkflowInvalid("商品预算分配总额超过任务总预算")
    if any(item.allocated_budget > account_config.product_budget_limit for item in allocations):
        raise WorkflowInvalid("单商品预算超过账户上限")
    if plan.allocation_mode == "MANUAL" and allocated <= 0:
        raise WorkflowInvalid("请先完成商品预算分配，再制定人工决策")

    task_products = {item.id: item for item in list_task_products(db, task_id)}
    allocation_snapshot = [
        {
            "task_product_id": item.task_product_id,
            "product_name": task_products[item.task_product_id].product_name_snapshot,
            "allocated_budget": str(item.allocated_budget),
        }
        for item in allocations
    ]
    row = DeliveryDecision(
        task_id=task.id, decision_type="START",
        decision_source="HUMAN", status="APPROVED",
        recommendation={
            "action": "START",
            "total_budget": str(total),
            "daily_budget": str(daily),
            "allocation_mode": plan.allocation_mode,
            "product_count": len(allocations),
            "product_allocations": allocation_snapshot,
        },
        reasoning=values["reasoning"].strip(),
        metrics_snapshot={"is_mock": True, "manually_defined": True},
    )
    db.add(row)
    db.flush()
    return row


def review_decision(db: Session, decision_id: int, values: dict):
    row = db.get(DeliveryDecision, decision_id)
    if row is None:
        raise WorkflowNotFound("投放决策不存在")
    if row.status != "PENDING_REVIEW":
        raise WorkflowInvalid("只有待审核的决策可以审核")
    row.status = "APPROVED" if values["approved"] else "REJECTED"
    row.reviewed_at = utc_now()
    row.review_comment = values.get("comment")
    if not values["approved"]:
        task = get_task(db, row.task_id)
        task.status = "CANCELLED"
    db.flush()
    return row


def list_executions(db: Session, task_id: int):
    get_task(db, task_id)
    return list(db.scalars(
        select(DeliveryExecutionRecord).where(DeliveryExecutionRecord.task_id == task_id)
        .order_by(DeliveryExecutionRecord.id.desc())
    ).all())


def execute_decision(db: Session, decision_id: int, idempotency_key: str):
    existing = db.scalar(select(DeliveryExecutionRecord).where(
        DeliveryExecutionRecord.idempotency_key == idempotency_key
    ))
    if existing is not None:
        if existing.decision_id != decision_id:
            raise WorkflowConflict("幂等键已被其他决策使用")
        return existing
    decision = db.get(DeliveryDecision, decision_id)
    if decision is None:
        raise WorkflowNotFound("投放决策不存在")
    if decision.status != "APPROVED":
        raise WorkflowInvalid("只有已批准的决策可以执行")
    task = get_task(db, decision.task_id)
    if task.status not in {"PENDING", "DRAFT"}:
        raise WorkflowInvalid("当前任务状态不允许执行")
    plan = get_budget_plan(db, task.id)
    allocations = list_allocations(db, task.id)
    allocated = sum((row.allocated_budget for row in allocations), Decimal("0.00"))
    if plan.allocation_mode == "MANUAL" and allocated <= 0:
        raise WorkflowInvalid("请先完成商品预算分配")
    if allocated > plan.total_budget:
        raise WorkflowInvalid("商品预算分配超过任务总预算")
    now = utc_now()
    record = DeliveryExecutionRecord(
        execution_no=f"EX-{now:%Y%m%d%H%M%S}-{uuid4().hex[:6].upper()}",
        idempotency_key=idempotency_key, task_id=task.id, decision_id=decision.id,
        execution_type="START", status="RUNNING",
        request_snapshot={
            "task_no": task.task_no, "strategy_snapshot": task.strategy_snapshot,
            "budget_plan": {"total_budget": str(plan.total_budget), "daily_budget": str(plan.daily_budget)},
            "allocations": [{"task_product_id": row.task_product_id, "allocated_budget": str(row.allocated_budget)} for row in allocations],
        }, result_snapshot={}, is_simulated=True, started_at=now,
    )
    db.add(record)
    task.status = "RUNNING"
    decision.status = "EXECUTING"
    db.flush()
    # Mock execution creates one internal ad-plan record per positively
    # allocated task product. No Qianchuan platform API is called.
    if not task.is_mock or not record.is_simulated:
        raise WorkflowInvalid("当前广告计划自动生成仅支持 Mock 执行")

    account = db.get(AdvertiserAccount, task.account_id)
    if account is None or not account.is_mock:
        raise WorkflowInvalid("Mock 投放任务必须关联 Mock 广告账户")

    allocations_by_product = {
        row.task_product_id: row
        for row in allocations
        if row.allocated_budget > Decimal("0.00")
    }
    task_products = {
        row.id: row
        for row in db.scalars(
            select(DeliveryTaskProduct).where(
                DeliveryTaskProduct.task_id == task.id
            )
        ).all()
    }
    total_allocated = sum(
        (row.allocated_budget for row in allocations_by_product.values()),
        Decimal("0.00"),
    )
    generated_plans = []
    if total_allocated > 0:
        remaining_daily = _money(plan.daily_budget)
        positive_allocations = list(allocations_by_product.values())
        for index, allocation in enumerate(positive_allocations):
            task_product = task_products.get(allocation.task_product_id)
            if task_product is None:
                raise WorkflowInvalid("预算分配关联的任务商品不存在")
            if index == len(positive_allocations) - 1:
                product_daily_budget = remaining_daily
            else:
                product_daily_budget = _money(
                    plan.daily_budget * allocation.allocated_budget / total_allocated
                )
                remaining_daily -= product_daily_budget

            ad_plan = AdPlan(
                account_id=task.account_id,
                plan_id=f"MOCK-{record.execution_no}-{task_product.id}",
                plan_name=f"{task_product.product_name_snapshot} · {task.task_no}",
                product_name=task_product.product_name_snapshot,
                product_id=task_product.product_id,
                delivery_task_id=task.id,
                delivery_execution_id=record.id,
                daily_budget=product_daily_budget,
                status="RUNNING",
                spend=Decimal("0.00"),
                revenue=Decimal("0.00"),
                roi=Decimal("0.0000"),
                stat_window="TODAY",
                data_updated_at=record.completed_at or now,
                is_mock=True,
            )
            db.add(ad_plan)
            generated_plans.append({
                "plan_id": ad_plan.plan_id,
                "product_id": task_product.product_id,
                "product_name": task_product.product_name_snapshot,
                "daily_budget": str(product_daily_budget),
            })

    # Keep execution, generated plans and task state in one transaction.
    record.status = "SUCCEEDED"
    record.result_snapshot = {
        "message": "模拟执行成功，已生成内部模拟广告计划，未向千川平台发送任何请求。",
        "simulated": True,
        "generated_plans": generated_plans,
    }
    record.completed_at = utc_now()
    task.status = "COMPLETED"
    task.completed_at = record.completed_at
    decision.status = "EXECUTED"
    plan.status = "CLOSED"
    db.flush()
    return record
