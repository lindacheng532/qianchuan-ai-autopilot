"""Delivery strategy domain service.

All operations are mock-only in this phase. No external Qianchuan API is called.
"""
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountProduct, AdvertiserAccount, Product
from app.models.delivery import DeliveryAccountConfig, DeliveryStrategy, DeliveryStrategyProduct, DeliveryTask


class DeliveryStrategyError(Exception):
    status_code = 400


class StrategyNotFound(DeliveryStrategyError):
    status_code = 404


class StrategyConflict(DeliveryStrategyError):
    status_code = 409


class StrategyInvalidState(DeliveryStrategyError):
    status_code = 422


def get_strategy(db: Session, strategy_id: int) -> DeliveryStrategy:
    row = db.get(DeliveryStrategy, strategy_id)
    if row is None:
        raise StrategyNotFound("投放策略不存在")
    return row


def _ensure_editable(strategy: DeliveryStrategy) -> None:
    if strategy.status not in {"DRAFT", "PAUSED"}:
        raise StrategyInvalidState("只有草稿或已暂停的策略允许修改配置，请先暂停策略")


def list_strategies(
    db: Session,
    account_id: int | None = None,
    status: str | None = None,
    decision_mode: str | None = None,
    offset: int = 0,
    limit: int = 50,
) -> list[DeliveryStrategy]:
    query = select(DeliveryStrategy).order_by(DeliveryStrategy.id.desc())
    if account_id is not None:
        query = query.where(DeliveryStrategy.account_id == account_id)
    if status:
        query = query.where(DeliveryStrategy.status == status.upper())
    if decision_mode:
        query = query.where(DeliveryStrategy.decision_mode == decision_mode.upper())
    return list(db.scalars(query.offset(offset).limit(limit)).all())


def create_strategy(db: Session, values: dict) -> DeliveryStrategy:
    account = db.get(AdvertiserAccount, values["account_id"])
    if account is None:
        raise StrategyNotFound("广告账户不存在")
    if account.status != "ACTIVE":
        raise StrategyInvalidState("停用的广告账户不能创建投放策略")
    row = DeliveryStrategy(**values, status="DRAFT", is_mock=True)
    db.add(row)
    db.flush()
    return row


def update_strategy(db: Session, strategy_id: int, values: dict) -> DeliveryStrategy:
    row = get_strategy(db, strategy_id)
    _ensure_editable(row)
    for key, value in values.items():
        setattr(row, key, value)
    row.version += 1
    db.flush()
    return row


def change_strategy_status(
    db: Session, strategy_id: int, target_status: str
) -> DeliveryStrategy:
    row = get_strategy(db, strategy_id)
    allowed = {
        "DRAFT": {"ACTIVE", "ARCHIVED"},
        "ACTIVE": {"PAUSED", "ARCHIVED"},
        "PAUSED": {"ACTIVE", "ARCHIVED"},
        "ARCHIVED": set(),
    }
    if target_status == row.status:
        return row
    if target_status not in allowed[row.status]:
        raise StrategyInvalidState(
            f"不允许将策略状态从 {row.status} 变更为 {target_status}"
        )
    if target_status == "ACTIVE":
        account = db.get(AdvertiserAccount, row.account_id)
        if account is None or account.status != "ACTIVE":
            raise StrategyInvalidState("广告账户已停用，不能启用策略")
        account_config = db.scalar(
            select(DeliveryAccountConfig).where(DeliveryAccountConfig.account_id == row.account_id)
        )
        if account_config is not None:
            try:
                configured_daily = Decimal(str(row.rule_config.get("daily_budget", 0)))
                strategy_roi_value = row.rule_config.get("target_roi")
                strategy_roi = Decimal(str(strategy_roi_value)) if strategy_roi_value is not None else None
            except (InvalidOperation, TypeError, ValueError) as exc:
                raise StrategyInvalidState("策略预算或目标 ROI 配置格式无效") from exc
            if configured_daily > account_config.daily_budget_limit:
                raise StrategyInvalidState(
                    f"策略每日预算超过账户上限 ¥{account_config.daily_budget_limit}"
                )
            if strategy_roi is not None and strategy_roi < account_config.min_roi:
                raise StrategyInvalidState(
                    f"策略目标 ROI 不能低于账户风险底线 {account_config.min_roi}"
                )
            product_roi = db.scalar(
                select(DeliveryStrategyProduct.target_roi)
                .where(
                    DeliveryStrategyProduct.strategy_id == row.id,
                    DeliveryStrategyProduct.status == "ACTIVE",
                    DeliveryStrategyProduct.target_roi.is_not(None),
                    DeliveryStrategyProduct.target_roi < account_config.min_roi,
                )
                .limit(1)
            )
            if product_roi is not None:
                raise StrategyInvalidState("商品目标 ROI 不能低于账户风险底线")
        # SessionLocal disables autoflush; persist pending account/product state changes
        # before validating the strategy's effective product associations.
        db.flush()
        active_products = db.scalar(
            select(DeliveryStrategyProduct.id)
            .join(AccountProduct, AccountProduct.id == DeliveryStrategyProduct.account_product_id)
            .join(Product, Product.id == DeliveryStrategyProduct.product_id)
            .where(
                DeliveryStrategyProduct.strategy_id == row.id,
                DeliveryStrategyProduct.status == "ACTIVE",
                AccountProduct.status == "ACTIVE",
                Product.status == "ACTIVE",
            )
            .limit(1)
        )
        if active_products is None:
            raise StrategyInvalidState("策略至少需要一个有效商品才能启用")
    row.status = target_status
    db.flush()
    return row


def list_strategy_products(
    db: Session, strategy_id: int
) -> list[DeliveryStrategyProduct]:
    get_strategy(db, strategy_id)
    query = (
        select(DeliveryStrategyProduct)
        .where(DeliveryStrategyProduct.strategy_id == strategy_id)
        .order_by(DeliveryStrategyProduct.priority, DeliveryStrategyProduct.id)
    )
    return list(db.scalars(query).all())


def add_strategy_product(
    db: Session, strategy_id: int, values: dict
) -> DeliveryStrategyProduct:
    strategy = get_strategy(db, strategy_id)
    _ensure_editable(strategy)
    link = db.get(AccountProduct, values["account_product_id"])
    if link is None:
        raise StrategyNotFound("商品与广告账户关联不存在")
    if link.account_id != strategy.account_id:
        raise StrategyInvalidState("商品关联的广告账户与策略所属账户不一致")
    if link.status != "ACTIVE":
        raise StrategyInvalidState("已停用的商品账户关联不能加入投放策略")
    product = db.get(Product, link.product_id)
    if product is None:
        raise StrategyNotFound("商品不存在")
    if product.status != "ACTIVE":
        raise StrategyInvalidState("已停用的商品不能加入投放策略")

    row = db.scalar(
        select(DeliveryStrategyProduct).where(
            DeliveryStrategyProduct.strategy_id == strategy_id,
            DeliveryStrategyProduct.account_product_id == link.id,
        )
    )
    if row is not None:
        if row.status == "ACTIVE":
            raise StrategyConflict("该商品已在策略中")
        row.status = "ACTIVE"
        row.priority = values.get("priority", 100)
        row.target_roi = values.get("target_roi")
    else:
        row = DeliveryStrategyProduct(
            strategy_id=strategy_id,
            account_product_id=link.id,
            product_id=product.id,
            priority=values.get("priority", 100),
            target_roi=values.get("target_roi"),
            status="ACTIVE",
        )
        db.add(row)
    strategy.version += 1
    db.flush()
    return row


def update_strategy_product(
    db: Session, strategy_id: int, strategy_product_id: int, values: dict
) -> DeliveryStrategyProduct:
    strategy = get_strategy(db, strategy_id)
    _ensure_editable(strategy)
    row = db.scalar(
        select(DeliveryStrategyProduct).where(
            DeliveryStrategyProduct.id == strategy_product_id,
            DeliveryStrategyProduct.strategy_id == strategy_id,
        )
    )
    if row is None:
        raise StrategyNotFound("策略商品不存在")
    if values.get("status") == "ACTIVE":
        link = db.get(AccountProduct, row.account_product_id)
        product = db.get(Product, row.product_id)
        if link is None or link.status != "ACTIVE" or product is None or product.status != "ACTIVE":
            raise StrategyInvalidState("商品或商品账户关联已停用，不能重新启用")
    for key, value in values.items():
        setattr(row, key, value)
    strategy.version += 1
    db.flush()
    return row


def remove_strategy_product(
    db: Session, strategy_id: int, strategy_product_id: int
) -> DeliveryStrategyProduct:
    strategy = get_strategy(db, strategy_id)
    _ensure_editable(strategy)
    row = db.scalar(
        select(DeliveryStrategyProduct).where(
            DeliveryStrategyProduct.id == strategy_product_id,
            DeliveryStrategyProduct.strategy_id == strategy_id,
        )
    )
    if row is None:
        raise StrategyNotFound("策略商品不存在")
    if row.status != "INACTIVE":
        row.status = "INACTIVE"
        strategy.version += 1
    db.flush()
    return row


def delete_strategy(db: Session, strategy_id: int) -> None:
    row = get_strategy(db, strategy_id)
    if row.status == "ACTIVE":
        raise StrategyInvalidState("运行中的策略不能删除，请先暂停或归档策略")
    existing_task_id = db.scalar(
        select(DeliveryTask.id).where(DeliveryTask.strategy_id == strategy_id).limit(1)
    )
    if existing_task_id is not None:
        raise StrategyConflict("该策略已有投放任务，不能删除；请保留策略并归档")
    products = db.scalars(
        select(DeliveryStrategyProduct).where(DeliveryStrategyProduct.strategy_id == strategy_id)
    ).all()
    for product in products:
        db.delete(product)
    db.flush()
    db.delete(row)
    db.flush()
