import pytest
from fastapi import HTTPException

from app.api.accounts import (
    create_login_account,
    link_login_account_advertiser_account,
    link_login_account_store,
    bind_discovered_store,
    list_available_login_account_stores,
    list_login_account_advertiser_accounts,
    list_login_account_stores,
    unlink_login_account_advertiser_account,
    unlink_login_account_store,
    update_login_account,
)
from app.api.products import create_store
from app.models import LoginAccountAdvertiserAccount, QianchuanLoginAccount
from app.schemas.accounts import LoginAccountCreate, LoginAccountUpdate, StoreBindRequest
from app.schemas.products import StoreCreate


def _login_account(db_session):
    return create_login_account(
        LoginAccountCreate(login_name="operator@example.com", display_name="运营主账号"),
        db_session,
    )


def _store(db_session):
    return create_store(
        StoreCreate(external_store_id="STORE-LOGIN-001", store_name="测试店铺"),
        db_session,
    )


def test_login_account_create_update_and_default_unauthorized(db_session):
    row = _login_account(db_session)
    assert row.authorization_status == "UNAUTHORIZED"
    assert row.authorization_method == "OFFICIAL_OAUTH"
    assert row.login_name == "operator@example.com"

    updated = update_login_account(
        row.id,
        LoginAccountUpdate(display_name="运营账号", remark="主店铺登录"),
        db_session,
    )
    assert updated.display_name == "运营账号"
    assert updated.remark == "主店铺登录"


def test_login_account_can_link_multiple_advertiser_accounts(db_session, account):
    login_account = _login_account(db_session)
    link_login_account_advertiser_account(login_account.id, account.id, db_session)

    rows = list_login_account_advertiser_accounts(login_account.id, db_session)
    assert [row.id for row in rows] == [account.id]
    assert db_session.query(LoginAccountAdvertiserAccount).count() == 1

    unlink_login_account_advertiser_account(login_account.id, account.id, db_session)
    assert db_session.query(LoginAccountAdvertiserAccount).count() == 0


def test_store_belongs_to_one_login_account_and_can_be_unlinked(db_session):
    login_account = _login_account(db_session)
    other_login_account = create_login_account(
        LoginAccountCreate(login_name="other@example.com", display_name="备用账号"),
        db_session,
    )
    store = _store(db_session)

    link_login_account_store(login_account.id, store.id, db_session)
    assert list_login_account_stores(login_account.id, db_session)[0].id == store.id

    with pytest.raises(HTTPException) as exc:
        link_login_account_store(other_login_account.id, store.id, db_session)
    assert exc.value.status_code == 409

    unlink_login_account_store(login_account.id, store.id, db_session)
    assert list_login_account_stores(login_account.id, db_session) == []


def test_inactive_login_account_cannot_be_linked(db_session):
    login_account = _login_account(db_session)
    store = _store(db_session)
    update_login_account(login_account.id, LoginAccountUpdate(status="INACTIVE"), db_session)

    with pytest.raises(HTTPException) as exc:
        link_login_account_store(login_account.id, store.id, db_session)
    assert exc.value.status_code == 422



def test_mock_login_account_discovers_and_binds_store(db_session):
    login_account = _login_account(db_session)

    candidates = list_available_login_account_stores(login_account.id, db_session)
    assert len(candidates) == 2
    assert all(item["is_mock"] for item in candidates)
    assert candidates[0]["already_bound"] is False

    bound = bind_discovered_store(
        login_account.id,
        StoreBindRequest(
            external_store_id=candidates[0]["external_store_id"],
            store_name=candidates[0]["store_name"],
        ),
        db_session,
    )
    assert bound.login_account_id == login_account.id
    assert bound.is_mock is True

    refreshed = list_available_login_account_stores(login_account.id, db_session)
    assert refreshed[0]["already_bound"] is True


def test_discovered_store_cannot_be_bound_to_two_login_accounts(db_session):
    first = _login_account(db_session)
    second = create_login_account(
        LoginAccountCreate(login_name="second@example.com", display_name="第二账号"),
        db_session,
    )
    candidate = list_available_login_account_stores(second.id, db_session)[0]
    occupied_store = create_store(
        StoreCreate(
            external_store_id=candidate["external_store_id"],
            store_name=candidate["store_name"],
            is_mock=True,
        ),
        db_session,
    )
    occupied_store.login_account_id = first.id
    db_session.flush()

    with pytest.raises(HTTPException) as exc:
        bind_discovered_store(
            second.id,
            StoreBindRequest(
                external_store_id=candidate["external_store_id"],
                store_name=candidate["store_name"],
            ),
            db_session,
        )
    assert exc.value.status_code == 409



def test_real_login_account_requires_oauth_before_store_discovery(db_session):
    login_account = create_login_account(
        LoginAccountCreate(
            login_name="real@example.com",
            display_name="真实账号",
            is_mock=False,
        ),
        db_session,
    )
    with pytest.raises(HTTPException) as exc:
        list_available_login_account_stores(login_account.id, db_session)
    assert exc.value.status_code == 403
