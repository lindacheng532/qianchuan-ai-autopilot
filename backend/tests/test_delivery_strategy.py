from decimal import Decimal

from app.models import AccountProduct, AdvertiserAccount, Product
from app.models.delivery import DeliveryAccountConfig, DeliveryStrategy, DeliveryStrategyProduct, DeliveryTask
from app.services import delivery_strategy as service


def _product_link(db_session, account, external_id="product-001"):
    product = Product(
        platform="QIANCHUAN",
        external_product_id=external_id,
        product_name="测试商品",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(product)
    db_session.flush()
    link = AccountProduct(
        account_id=account.id,
        product_id=product.id,
        status="ACTIVE",
    )
    db_session.add(link)
    db_session.flush()
    return product, link


def _strategy(db_session, account):
    return service.create_strategy(
        db_session,
        {
            "name": "测试投放策略",
            "account_id": account.id,
            "decision_mode": "AI_ASSISTED",
            "objective": "ROI",
            "description": None,
            "rule_config": {},
        },
    )


def test_create_and_update_strategy_versions(db_session, account):
    strategy = _strategy(db_session, account)
    assert strategy.status == "DRAFT"
    assert strategy.version == 1
    service.update_strategy(db_session, strategy.id, {"name": "更新后的策略"})
    assert strategy.name == "更新后的策略"
    assert strategy.version == 2


def test_strategy_requires_active_product_before_activation(db_session, account):
    strategy = _strategy(db_session, account)
    try:
        service.change_strategy_status(db_session, strategy.id, "ACTIVE")
        assert False, "策略没有商品时不应允许启用"
    except service.StrategyInvalidState as exc:
        assert "至少需要一个有效商品" in str(exc)


def test_add_product_and_activate_strategy(db_session, account):
    product, link = _product_link(db_session, account)
    strategy = _strategy(db_session, account)
    row = service.add_strategy_product(
        db_session,
        strategy.id,
        {"account_product_id": link.id, "priority": 10, "target_roi": None},
    )
    assert row.product_id == product.id
    assert strategy.version == 2
    service.change_strategy_status(db_session, strategy.id, "ACTIVE")
    assert strategy.status == "ACTIVE"


def test_reject_product_link_from_another_account(db_session, account):
    other = AdvertiserAccount(
        account_id="mock-account-002",
        account_name="另一个账户",
        platform="QIANCHUAN",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(other)
    db_session.flush()
    _, link = _product_link(db_session, other)
    strategy = _strategy(db_session, account)

    try:
        service.add_strategy_product(
            db_session,
            strategy.id,
            {"account_product_id": link.id, "priority": 100, "target_roi": None},
        )
        assert False, "不应允许跨账户关联商品"
    except service.StrategyInvalidState as exc:
        assert "账户与策略所属账户不一致" in str(exc)


def test_cannot_activate_strategy_when_underlying_product_link_was_disabled(db_session, account):
    _, link = _product_link(db_session, account)
    strategy = _strategy(db_session, account)
    service.add_strategy_product(
        db_session,
        strategy.id,
        {"account_product_id": link.id, "priority": 100, "target_roi": None},
    )
    link.status = "INACTIVE"

    try:
        service.change_strategy_status(db_session, strategy.id, "ACTIVE")
        assert False, "商品账户关联停用后不应允许启用策略"
    except service.StrategyInvalidState as exc:
        assert "至少需要一个有效商品" in str(exc)


def test_archived_strategy_is_terminal(db_session, account):
    strategy = _strategy(db_session, account)
    service.change_strategy_status(db_session, strategy.id, "ARCHIVED")
    try:
        service.change_strategy_status(db_session, strategy.id, "ACTIVE")
        assert False, "归档策略不允许重新启用"
    except service.StrategyInvalidState as exc:
        assert "不允许" in str(exc)


def test_strategy_activation_respects_account_budget_guardrail(db_session, account):
    _, link = _product_link(db_session, account)
    strategy = _strategy(db_session, account)
    strategy.rule_config = {"daily_budget": 500, "target_roi": 3}
    service.add_strategy_product(
        db_session, strategy.id,
        {"account_product_id": link.id, "priority": 100, "target_roi": None},
    )
    db_session.add(DeliveryAccountConfig(
        account_id=account.id, default_decision_mode="AI_ASSISTED",
        daily_budget_limit=Decimal("300.00"), total_budget_limit=Decimal("10000.00"),
        product_budget_limit=Decimal("1000.00"), min_roi=Decimal("1.0000"),
        max_active_products=100, risk_config={}, is_mock=True,
    ))
    db_session.flush()

    try:
        service.change_strategy_status(db_session, strategy.id, "ACTIVE")
        assert False, "策略每日预算超过账户上限时不应启用"
    except service.StrategyInvalidState as exc:
        assert "超过账户上限" in str(exc)


def test_delete_strategy_without_tasks_removes_strategy_and_product_links(db_session, account):
    _, link = _product_link(db_session, account)
    strategy = _strategy(db_session, account)
    service.add_strategy_product(db_session, strategy.id, {
        "account_product_id": link.id, "priority": 10, "target_roi": None,
    })
    strategy_id = strategy.id

    service.delete_strategy(db_session, strategy_id)

    assert db_session.get(DeliveryStrategy, strategy_id) is None
    assert db_session.query(DeliveryStrategyProduct).filter_by(strategy_id=strategy_id).count() == 0


def test_delete_strategy_with_tasks_is_rejected(db_session, account):
    strategy = _strategy(db_session, account)
    task = DeliveryTask(
        task_no="DT-STRATEGY-DELETE-TEST", strategy_id=strategy.id,
        account_id=account.id, strategy_version=strategy.version,
        decision_mode=strategy.decision_mode, objective=strategy.objective,
        strategy_snapshot={}, status="PENDING", is_mock=True,
    )
    db_session.add(task)
    db_session.flush()

    try:
        service.delete_strategy(db_session, strategy.id)
        assert False, "已有投放任务的策略不应被删除"
    except service.StrategyConflict as exc:
        assert "已有投放任务" in str(exc)
    assert db_session.get(DeliveryStrategy, strategy.id) is not None


def test_active_strategy_cannot_be_deleted(db_session, account):
    _, link = _product_link(db_session, account)
    strategy = _strategy(db_session, account)
    service.add_strategy_product(db_session, strategy.id, {
        "account_product_id": link.id, "priority": 10, "target_roi": None,
    })
    service.change_strategy_status(db_session, strategy.id, "ACTIVE")

    try:
        service.delete_strategy(db_session, strategy.id)
        assert False, "运行中的策略不应被删除"
    except service.StrategyInvalidState as exc:
        assert "运行中的策略不能删除" in str(exc)
