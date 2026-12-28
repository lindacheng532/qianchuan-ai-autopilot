from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import AdvertiserAccount


def test_product_center_end_to_end_api_workflow(db_session, monkeypatch):
    """Exercise the product-center HTTP routes against an isolated SQLite database."""

    def override_get_db():
        yield db_session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    client = TestClient(app)
    base = settings.api_prefix

    # Create and read a store through the public API.
    response = client.post(
        f"{base}/stores",
        json={
            "platform": "QIANCHUAN",
            "external_store_id": "STORE-INTEGRATION-001",
            "store_name": "商品中心集成测试店铺",
            "is_mock": True,
        },
    )
    assert response.status_code == 201, response.text
    store = response.json()
    store_id = store["id"]

    response = client.get(f"{base}/stores")
    assert response.status_code == 200, response.text
    assert any(row["id"] == store_id for row in response.json())

    # Create and read a product through the public API.
    response = client.post(
        f"{base}/products",
        json={
            "platform": "QIANCHUAN",
            "external_product_id": "PRODUCT-INTEGRATION-001",
            "product_name": "商品中心集成测试商品",
            "product_code": "INTEGRATION-001",
            "category": "测试分类",
            "is_mock": True,
        },
    )
    assert response.status_code == 201, response.text
    product = response.json()
    product_id = product["id"]

    # Link, unlink, and relink an advertiser account; the same association is reactivated.
    account = AdvertiserAccount(
        account_id="ACCOUNT-PRODUCT-INTEGRATION-001",
        account_name="商品关联集成测试账户",
        platform="QIANCHUAN",
        status="ACTIVE",
        is_mock=True,
    )
    db_session.add(account)
    db_session.commit()
    account_link_url = f"{base}/products/{product_id}/accounts/{account.id}"

    response = client.post(account_link_url)
    assert response.status_code == 201, response.text
    account_link = response.json()
    account_link_id = account_link["id"]
    assert account_link["status"] == "ACTIVE"

    response = client.post(account_link_url)
    assert response.status_code == 409, response.text

    response = client.delete(account_link_url)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "INACTIVE"

    response = client.get(f"{base}/products/{product_id}/accounts")
    assert response.status_code == 200, response.text
    assert response.json()[0]["status"] == "INACTIVE"

    response = client.post(account_link_url)
    assert response.status_code == 201, response.text
    relinked_account = response.json()
    assert relinked_account["id"] == account_link_id
    assert relinked_account["status"] == "ACTIVE"

    response = client.get(f"{base}/products/{product_id}/accounts")
    assert response.status_code == 200, response.text
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "ACTIVE"

    response = client.get(f"{base}/products")
    assert response.status_code == 200, response.text
    assert any(row["id"] == product_id for row in response.json())

    # Link, reject duplicate linking, soft-unlink, and reactivate the same row.
    link_url = f"{base}/stores/{store_id}/products/{product_id}"
    response = client.post(link_url, json={})
    assert response.status_code == 201, response.text
    association = response.json()
    association_id = association["id"]
    assert association["listing_status"] == "ACTIVE"

    response = client.post(link_url, json={})
    assert response.status_code == 409, response.text

    response = client.delete(link_url)
    assert response.status_code == 200, response.text
    assert response.json()["listing_status"] == "INACTIVE"
    assert response.json()["unlisted_at"] is not None

    response = client.post(link_url, json={})
    assert response.status_code == 201, response.text
    relisted = response.json()
    assert relisted["id"] == association_id
    assert relisted["listing_status"] == "ACTIVE"
    assert relisted["unlisted_at"] is None

    response = client.get(f"{base}/stores/{store_id}/products")
    assert response.status_code == 200, response.text
    assert len(response.json()) == 1
    assert response.json()[0]["product"]["id"] == product_id

    # Create two chronological cost versions and verify the previous period closes.
    costs_url = f"{base}/products/{product_id}/costs"
    response = client.post(
        costs_url,
        json={
            "purchase_cost": "30.00",
            "packaging_cost": "2.00",
            "shipping_cost": "5.00",
            "platform_commission_rate": "0.05000",
            "other_cost": "1.00",
            "effective_from": "2026-01-01T00:00:00",
            "change_reason": "集成测试第一版成本",
        },
    )
    assert response.status_code == 201, response.text
    first_cost = response.json()
    assert first_cost["version"] == 1

    response = client.post(
        costs_url,
        json={
            "purchase_cost": "32.00",
            "packaging_cost": "2.00",
            "shipping_cost": "5.00",
            "platform_commission_rate": "0.05000",
            "other_cost": "1.00",
            "effective_from": "2026-06-01T00:00:00",
            "change_reason": "集成测试第二版成本",
        },
    )
    assert response.status_code == 201, response.text
    second_cost = response.json()
    assert second_cost["version"] == 2
    assert second_cost["effective_to"] is None

    response = client.get(costs_url)
    assert response.status_code == 200, response.text
    versions = response.json()
    assert [row["version"] for row in versions] == [2, 1]
    assert versions[1]["effective_to"] == "2026-06-01T00:00:00"

    response = client.get(
        costs_url,
        params={"effective_at": "2026-03-01T00:00:00"},
    )
    assert response.status_code == 200, response.text
    assert len(response.json()) == 1
    assert response.json()[0]["version"] == 1

    # An overlapping backdated period must fail without creating another version.
    response = client.post(
        costs_url,
        json={
            "purchase_cost": "31.00",
            "effective_from": "2026-03-01T00:00:00",
            "effective_to": "2026-05-01T00:00:00",
            "change_reason": "集成测试重叠区间",
        },
    )
    assert response.status_code == 409, response.text

    response = client.get(costs_url)
    assert response.status_code == 200, response.text
    assert len(response.json()) == 2



def test_mock_login_account_store_binding_and_product_sync_api(db_session, monkeypatch):
    def override_get_db():
        yield db_session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    client = TestClient(app)
    base = settings.api_prefix

    response = client.post(
        f"{base}/accounts/login-accounts",
        json={
            "login_name": "store-sync@example.com",
            "display_name": "店铺同步测试账号",
            "is_mock": True,
        },
    )
    assert response.status_code == 201, response.text
    login_account_id = response.json()["id"]

    response = client.get(
        f"{base}/accounts/login-accounts/{login_account_id}/available-stores"
    )
    assert response.status_code == 200, response.text
    candidates = response.json()
    assert len(candidates) == 2
    assert all(row["is_mock"] for row in candidates)

    response = client.post(
        f"{base}/accounts/login-accounts/{login_account_id}/stores/bind",
        json={
            "external_store_id": candidates[0]["external_store_id"],
            "store_name": candidates[0]["store_name"],
        },
    )
    assert response.status_code == 201, response.text
    store_id = response.json()["id"]
    assert response.json()["login_account_id"] == login_account_id

    response = client.post(f"{base}/stores/{store_id}/sync-products")
    assert response.status_code == 200, response.text
    synced = response.json()
    assert len(synced) == 2
    assert {row["listing_status"] for row in synced} == {"ACTIVE", "INACTIVE"}
    assert all(row["product"]["is_mock"] for row in synced)

    response = client.get(f"{base}/stores/{store_id}/products")
    assert response.status_code == 200, response.text
    assert len(response.json()) == 2

    # Product management only exposes products linked to a bound store.
    response = client.post(
        f"{base}/products",
        json={
            "platform": "QIANCHUAN",
            "external_product_id": "UNLINKED-MANUAL-PRODUCT",
            "product_name": "未关联店铺的旧商品",
            "is_mock": True,
        },
    )
    assert response.status_code == 201, response.text

    response = client.get(f"{base}/products", params={"linked_store_only": "true"})
    assert response.status_code == 200, response.text
    assert len(response.json()) == 2
    assert all(row["external_product_id"] != "UNLINKED-MANUAL-PRODUCT" for row in response.json())
