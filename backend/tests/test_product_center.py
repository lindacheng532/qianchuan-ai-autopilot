from datetime import datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.api.products import (
    create_product,
    create_product_cost,
    create_store,
    link_product_account,
    link_store_product,
    list_product_costs,
    unlink_product_account,
    unlink_store_product,
    update_product,
)
from app.models import AccountProduct, Product, ProductCost, QianchuanLoginAccount
from app.schemas.products import (
    ProductCostCreate,
    ProductCreate,
    ProductUpdate,
    StoreCreate,
    StoreProductCreate,
)
from app.services.product_center import (
    InvalidResourceState,
    ResourceConflict,
    create_product_cost as service_create_cost,
    sync_mock_store_products,
    sync_store_products,
)


def _create_store(db_session, external_id="STORE-API-001"):
    return create_store(
        StoreCreate(
            platform="qianchuan",
            external_store_id=external_id,
            store_name="测试店铺",
            is_mock=True,
        ),
        db_session,
    )


def _bind_store_to_login_account(db_session, store):
    login_account = QianchuanLoginAccount(
        platform="QIANCHUAN",
        login_name=f"login-{store.external_store_id}@example.com",
        display_name="测试登录账号",
        is_mock=True,
    )
    db_session.add(login_account)
    db_session.flush()
    store.login_account_id = login_account.id
    db_session.flush()
    return login_account


def _create_product(db_session, external_id="PRODUCT-API-001"):
    return create_product(
        ProductCreate(
            platform="qianchuan",
            external_product_id=external_id,
            product_name="测试商品",
            is_mock=True,
        ),
        db_session,
    )


def test_store_and_product_crud(db_session):
    store = _create_store(db_session)
    product = _create_product(db_session)

    assert store.platform == "QIANCHUAN"
    assert store.status == "ACTIVE"
    assert product.product_name == "测试商品"

    updated = update_product(
        product.id,
        ProductUpdate(product_name="更新后的商品", category="家居"),
        db_session,
    )
    assert updated.product_name == "更新后的商品"
    assert updated.category == "家居"


def test_store_product_link_unlink_and_reactivate(db_session):
    store = _create_store(db_session)
    product = _create_product(db_session)

    linked = link_store_product(
        store.id,
        product.id,
        StoreProductCreate(external_listing_id="LISTING-001"),
        db_session,
    )
    assert linked.listing_status == "ACTIVE"

    with pytest.raises(HTTPException) as exc:
        link_store_product(store.id, product.id, StoreProductCreate(), db_session)
    assert exc.value.status_code == 409

    unlinked = unlink_store_product(store.id, product.id, db_session)
    assert unlinked.listing_status == "INACTIVE"
    assert unlinked.unlisted_at is not None

    relinked = link_store_product(
        store.id,
        product.id,
        StoreProductCreate(external_listing_id="LISTING-002"),
        db_session,
    )
    assert relinked.id == linked.id
    assert relinked.listing_status == "ACTIVE"
    assert relinked.unlisted_at is None


def test_product_can_be_associated_with_multiple_ad_accounts(db_session, account):
    product = _create_product(db_session)
    linked = link_product_account(product.id, account.id, db_session)
    assert linked.status == "ACTIVE"
    assert linked.first_promoted_at is not None

    unlinked = unlink_product_account(product.id, account.id, db_session)
    assert unlinked.status == "INACTIVE"
    assert db_session.query(AccountProduct).count() == 1


def test_cost_versions_close_previous_open_period_and_keep_history(db_session):
    product = _create_product(db_session)
    first = create_product_cost(
        product.id,
        ProductCostCreate(
            purchase_cost=Decimal("20.00"),
            effective_from=datetime(2026, 1, 1),
        ),
        db_session,
    )
    second = create_product_cost(
        product.id,
        ProductCostCreate(
            purchase_cost=Decimal("22.00"),
            effective_from=datetime(2026, 6, 1),
        ),
        db_session,
    )

    assert first.version == 1
    assert first.effective_to == datetime(2026, 6, 1)
    assert second.version == 2
    assert second.effective_to is None
    assert [row.version for row in list_product_costs(product.id, None, db_session)] == [2, 1]


def test_cost_version_rejects_overlapping_backdated_period(db_session):
    product = _create_product(db_session)
    create_product_cost(
        product.id,
        ProductCostCreate(
            effective_from=datetime(2026, 1, 1),
            effective_to=datetime(2026, 4, 1),
        ),
        db_session,
    )

    with pytest.raises(HTTPException) as exc:
        create_product_cost(
            product.id,
            ProductCostCreate(
                effective_from=datetime(2026, 3, 1),
                effective_to=datetime(2026, 5, 1),
            ),
            db_session,
        )
    assert exc.value.status_code == 409
    assert db_session.query(ProductCost).count() == 1


def test_cost_create_rejects_unknown_product(db_session):
    with pytest.raises(HTTPException) as exc:
        create_product_cost(
            99999,
            ProductCostCreate(effective_from=datetime(2026, 1, 1)),
            db_session,
        )
    assert exc.value.status_code == 404


def test_store_link_rejects_inactive_product(db_session):
    product = _create_product(db_session)
    store = _create_store(db_session)
    update_product(product.id, ProductUpdate(status="INACTIVE"), db_session)

    with pytest.raises(HTTPException) as exc:
        link_store_product(store.id, product.id, StoreProductCreate(), db_session)
    assert exc.value.status_code == 422


def test_cost_version_schema_rejects_invalid_range():
    with pytest.raises(ValueError):
        ProductCostCreate(
            effective_from=datetime(2026, 6, 1),
            effective_to=datetime(2026, 5, 1),
        )


def test_direct_service_overlap_error_is_domain_conflict(db_session):
    product = _create_product(db_session)
    service_create_cost(db_session, product.id, {
        "effective_from": datetime(2026, 1, 1),
        "effective_to": datetime(2026, 5, 1),
    })
    db_session.flush()

    with pytest.raises(ResourceConflict):
        service_create_cost(db_session, product.id, {
            "effective_from": datetime(2026, 4, 1),
            "effective_to": datetime(2026, 6, 1),
        })
    db_session.rollback()



def test_mock_store_product_sync_imports_products_and_updates_listing_status(db_session):
    store = _create_store(db_session)
    _bind_store_to_login_account(db_session, store)

    first_sync = sync_mock_store_products(db_session, store.id)
    assert len(first_sync) == 2
    assert {product.status for _, product in first_sync} == {"ACTIVE"}
    assert {link.listing_status for link, _ in first_sync} == {"ACTIVE", "INACTIVE"}
    assert all(product.is_mock for _, product in first_sync)

    second_sync = sync_mock_store_products(db_session, store.id)
    assert len(second_sync) == 2
    assert db_session.query(Product).count() == 2
    assert {link.listing_status for link, _ in second_sync} == {"ACTIVE", "INACTIVE"}


def test_real_store_product_sync_is_not_faked(db_session):
    store = _create_store(db_session, external_id="STORE-REAL-001")
    _bind_store_to_login_account(db_session, store)
    store.is_mock = False
    db_session.flush()

    with pytest.raises(InvalidResourceState):
        sync_mock_store_products(db_session, store.id)



def test_store_product_sync_matches_external_id_and_updates_listing_authoritatively(db_session):
    store = _create_store(db_session, external_id="STORE-SNAPSHOT-001")
    _bind_store_to_login_account(db_session, store)
    store.is_mock = False
    db_session.flush()

    first = sync_store_products(db_session, store.id, [{
        "external_product_id": "DY-ITEM-001",
        "product_name": "平台商品初始名称",
        "category": "家居",
        "listing_status": "ACTIVE",
    }], is_mock=False)
    db_session.flush()
    product_id = first[0][1].id
    link_id = first[0][0].id

    second = sync_store_products(db_session, store.id, [{
        "external_product_id": "DY-ITEM-001",
        "product_name": "平台商品更新名称",
        "category": "家居用品",
        "listing_status": "INACTIVE",
    }], is_mock=False)
    db_session.flush()

    assert second[0][1].id == product_id
    assert second[0][0].id == link_id
    assert second[0][1].product_name == "平台商品更新名称"
    assert second[0][0].listing_status == "INACTIVE"
    assert second[0][0].unlisted_at is not None
    assert db_session.query(Product).filter_by(external_product_id="DY-ITEM-001").count() == 1

    # An empty complete snapshot means this store no longer lists the product.
    sync_store_products(db_session, store.id, [], is_mock=False)
    db_session.flush()
    assert second[0][0].listing_status == "INACTIVE"
    assert db_session.query(Product).filter_by(id=product_id).count() == 1


def test_store_product_sync_rejects_duplicate_external_ids_in_one_snapshot(db_session):
    store = _create_store(db_session, external_id="STORE-SNAPSHOT-002")
    _bind_store_to_login_account(db_session, store)
    store.is_mock = False
    db_session.flush()
    duplicate_rows = [
        {"external_product_id": "DY-DUP-001", "product_name": "商品 A", "listing_status": "ACTIVE"},
        {"external_product_id": "DY-DUP-001", "product_name": "商品 B", "listing_status": "ACTIVE"},
    ]

    with pytest.raises(ResourceConflict):
        sync_store_products(db_session, store.id, duplicate_rows, is_mock=False)
