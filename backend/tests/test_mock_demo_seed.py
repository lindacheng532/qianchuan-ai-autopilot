from sqlalchemy import func, select

from app.models import (
    AccountProduct,
    AdPlan,
    AdvertiserAccount,
    LoginAccountAdvertiserAccount,
    MetricSnapshot,
    MonitorRule,
    Product,
    ProductCost,
    QianchuanLoginAccount,
    Store,
    StoreProduct,
)
from app.services.bootstrap.seed import seed_demo_data


def _count(db_session, model):
    return db_session.scalar(select(func.count()).select_from(model))


def test_seed_demo_data_populates_related_mock_records(db_session):
    seed_demo_data(db_session)

    assert _count(db_session, AdvertiserAccount) == 2
    assert _count(db_session, QianchuanLoginAccount) == 2
    assert _count(db_session, LoginAccountAdvertiserAccount) == 2
    assert _count(db_session, Store) == 3
    assert _count(db_session, Product) == 8
    assert _count(db_session, StoreProduct) == 9
    assert _count(db_session, AccountProduct) == 8
    assert _count(db_session, ProductCost) == 8
    assert _count(db_session, AdPlan) == 5
    assert _count(db_session, MetricSnapshot) == 15
    assert _count(db_session, MonitorRule) == 1

    assert db_session.scalar(select(func.count()).select_from(Product).where(Product.is_mock.is_(True))) == 8
    assert db_session.scalar(select(func.count()).select_from(AdPlan).where(AdPlan.product_id.is_not(None))) == 5


def test_seed_demo_data_is_idempotent_and_preserves_existing_rows(db_session):
    seed_demo_data(db_session)
    seed_demo_data(db_session)

    assert _count(db_session, AdvertiserAccount) == 2
    assert _count(db_session, QianchuanLoginAccount) == 2
    assert _count(db_session, Store) == 3
    assert _count(db_session, Product) == 8
    assert _count(db_session, StoreProduct) == 9
    assert _count(db_session, ProductCost) == 8
    assert _count(db_session, AdPlan) == 5
    assert _count(db_session, MetricSnapshot) == 15
