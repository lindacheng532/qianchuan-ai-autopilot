from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    AccountProduct,
    AdvertiserAccount,
    Product,
    ProductCost,
    ProductMetricSnapshot,
    Store,
    StoreProduct,
)


def _store(db_session):
    row = Store(
        platform="QIANCHUAN",
        external_store_id="STORE-001",
        store_name="测试店铺",
        is_mock=True,
    )
    db_session.add(row)
    db_session.flush()
    return row


def _product(db_session):
    row = Product(
        platform="QIANCHUAN",
        external_product_id="PRODUCT-001",
        product_name="测试商品",
        is_mock=True,
    )
    db_session.add(row)
    db_session.flush()
    return row


def test_product_belongs_to_store_and_can_be_promoted_by_multiple_accounts(
    db_session, account
):
    store = _store(db_session)
    product = _product(db_session)
    second_account = AdvertiserAccount(
        account_id="mock-account-002",
        account_name="第二测试账户",
        platform="QIANCHUAN",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(second_account)
    db_session.flush()
    db_session.add(StoreProduct(store_id=store.id, product_id=product.id))
    db_session.add_all([
        AccountProduct(account_id=account.id, product_id=product.id),
        AccountProduct(account_id=second_account.id, product_id=product.id),
    ])
    db_session.commit()

    assert db_session.query(StoreProduct).filter_by(product_id=product.id).count() == 1
    assert db_session.query(AccountProduct).filter_by(product_id=product.id).count() == 2


def test_store_product_relationship_rejects_duplicate_pair(db_session):
    store = _store(db_session)
    product = _product(db_session)
    db_session.add(StoreProduct(store_id=store.id, product_id=product.id))
    db_session.commit()

    db_session.add(StoreProduct(store_id=store.id, product_id=product.id))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_product_cost_keeps_historical_versions(db_session):
    product = _product(db_session)
    first_effective = datetime(2026, 1, 1)
    second_effective = datetime(2026, 6, 1)
    first = ProductCost(
        product_id=product.id,
        version=1,
        purchase_cost=Decimal("20.00"),
        packaging_cost=Decimal("1.50"),
        shipping_cost=Decimal("3.00"),
        platform_commission_rate=Decimal("0.05000"),
        other_cost=Decimal("0.50"),
        effective_from=first_effective,
        effective_to=second_effective,
    )
    second = ProductCost(
        product_id=product.id,
        version=2,
        purchase_cost=Decimal("22.00"),
        packaging_cost=Decimal("1.50"),
        shipping_cost=Decimal("3.00"),
        platform_commission_rate=Decimal("0.05000"),
        other_cost=Decimal("0.50"),
        effective_from=second_effective,
    )
    db_session.add_all([first, second])
    db_session.commit()

    versions = (
        db_session.query(ProductCost)
        .filter_by(product_id=product.id)
        .order_by(ProductCost.version.asc())
        .all()
    )
    assert [item.version for item in versions] == [1, 2]
    assert versions[0].effective_to == second_effective
    assert versions[1].effective_to is None


def test_product_cost_rejects_invalid_effective_range(db_session):
    product = _product(db_session)
    db_session.add(
        ProductCost(
            product_id=product.id,
            version=1,
            effective_from=datetime(2026, 6, 1),
            effective_to=datetime(2026, 5, 1),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_product_metric_snapshot_is_store_scoped_and_marks_mock_data(db_session):
    store = _store(db_session)
    product = _product(db_session)
    captured_at = datetime.utcnow()
    snapshot = ProductMetricSnapshot(
        product_id=product.id,
        store_id=store.id,
        stat_window="TODAY",
        order_count=10,
        paid_order_count=8,
        gross_revenue=Decimal("800.00"),
        refund_amount=Decimal("20.00"),
        source="MOCK",
        source_updated_at=captured_at - timedelta(minutes=1),
        captured_at=captured_at,
        quality_status="OK",
        quality_flags=[],
        is_mock=True,
    )
    db_session.add(snapshot)
    db_session.commit()

    saved = db_session.query(ProductMetricSnapshot).one()
    assert saved.gross_revenue == Decimal("800.00")
    assert saved.is_mock is True
    assert saved.source == "MOCK"


def test_legacy_ad_plan_can_be_linked_to_product_without_replacing_product_name(
    db_session, plan
):
    product = _product(db_session)
    plan.product_id = product.id
    db_session.commit()

    db_session.refresh(plan)
    assert plan.product_id == product.id
    assert plan.product_name == "测试商品"
