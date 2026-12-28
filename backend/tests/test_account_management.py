import pytest
from fastapi import HTTPException

from app.api.accounts import (
    create_login_account,
    link_login_account_advertiser_account,
    link_login_account_store,
    list_login_account_advertiser_accounts,
    list_login_account_stores,
    unlink_login_account_advertiser_account,
    unlink_login_account_store,
    update_login_account,
)
from app.api.products import create_store
from app.models import LoginAccountAdvertiserAccount, QianchuanLoginAccount
from app.schemas.accounts import LoginAccountCreate, LoginAccountUpdate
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
