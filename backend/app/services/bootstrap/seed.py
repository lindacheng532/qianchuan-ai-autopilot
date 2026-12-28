from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utc_now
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
)

DEMO_ACCOUNTS = (
    ("MOCK-AD-001", "演示广告账户 A"),
    ("MOCK-AD-002", "演示广告账户 B"),
)

DEMO_LOGIN_ACCOUNTS = (
    ("mock-login-a", "模拟千川登录账号 A"),
    ("mock-login-b", "模拟千川登录账号 B"),
)

DEMO_STORES = (
    ("MOCK-STORE-001", "演示抖音店铺 A", 0),
    ("MOCK-STORE-002", "演示抖音店铺 B", 0),
    ("MOCK-STORE-003", "演示抖音店铺 C", 1),
)

DEMO_PRODUCTS = (
    ("MOCK-PRODUCT-001", "家居收纳盒", "家居日用", 0),
    ("MOCK-PRODUCT-002", "厨房置物架", "厨房用品", 0),
    ("MOCK-PRODUCT-003", "衣柜分层架", "家居日用", 0),
    ("MOCK-PRODUCT-004", "便携清洁刷", "清洁用品", 1),
    ("MOCK-PRODUCT-005", "桌面收纳架", "家居日用", 1),
    ("MOCK-PRODUCT-006", "硅胶厨房铲", "厨房用品", 1),
    ("MOCK-PRODUCT-007", "旅行分装瓶", "出行用品", 2),
    ("MOCK-PRODUCT-008", "抽屉整理盒", "家居日用", 2),
)

DEMO_STORE_PRODUCTS = {
    0: ("MOCK-PRODUCT-001", "MOCK-PRODUCT-002", "MOCK-PRODUCT-003", "MOCK-PRODUCT-004"),
    1: ("MOCK-PRODUCT-003", "MOCK-PRODUCT-005", "MOCK-PRODUCT-006"),
    2: ("MOCK-PRODUCT-007", "MOCK-PRODUCT-008"),
}

DEMO_PLANS = (
    {
        "plan_id": "PLAN-1001", "account_index": 0, "product_external_id": "MOCK-PRODUCT-001",
        "plan_name": "家居收纳爆款放量", "status": "RUNNING",
        "spend": Decimal("186.50"), "revenue": Decimal("210.00"),
    },
    {
        "plan_id": "PLAN-1002", "account_index": 0, "product_external_id": "MOCK-PRODUCT-002",
        "plan_name": "厨房用品测款计划", "status": "RUNNING",
        "spend": Decimal("82.30"), "revenue": Decimal("160.00"),
    },
    {
        "plan_id": "PLAN-2001", "account_index": 1, "product_external_id": "MOCK-PRODUCT-003",
        "plan_name": "衣柜收纳稳定投放", "status": "PAUSED",
        "spend": Decimal("235.00"), "revenue": Decimal("260.00"),
    },
    {
        "plan_id": "PLAN-2002", "account_index": 1, "product_external_id": "MOCK-PRODUCT-004",
        "plan_name": "清洁用品 ROI 测试", "status": "RUNNING",
        "spend": Decimal("145.00"), "revenue": Decimal("310.00"),
    },
    {
        "plan_id": "PLAN-2003", "account_index": 1, "product_external_id": "MOCK-PRODUCT-005",
        "plan_name": "桌面收纳扩量计划", "status": "RUNNING",
        "spend": Decimal("320.00"), "revenue": Decimal("288.00"),
    },
)


def _get_or_create(db: Session, model, lookup: dict, defaults: dict):
    row = db.scalar(select(model).filter_by(**lookup))
    if row is None:
        row = model(**lookup, **defaults)
        db.add(row)
        db.flush()
    return row


def _seed_accounts(db: Session):
    accounts = [
        _get_or_create(
            db, AdvertiserAccount, {"account_id": account_id},
            {"account_name": account_name, "platform": "QIANCHUAN", "status": "ACTIVE", "is_mock": True},
        )
        for account_id, account_name in DEMO_ACCOUNTS
    ]
    login_accounts = [
        _get_or_create(
            db, QianchuanLoginAccount, {"platform": "QIANCHUAN", "login_name": login_name},
            {
                "display_name": display_name,
                "status": "ACTIVE",
                "authorization_status": "AUTHORIZED",
                "authorization_method": "MOCK",
                "is_mock": True,
                "remark": "系统自动生成的 Mock 演示账号",
            },
        )
        for login_name, display_name in DEMO_LOGIN_ACCOUNTS
    ]

    for login_index, account_index in ((0, 0), (1, 1)):
        relation = db.scalar(select(LoginAccountAdvertiserAccount).where(
            LoginAccountAdvertiserAccount.login_account_id == login_accounts[login_index].id,
            LoginAccountAdvertiserAccount.advertiser_account_id == accounts[account_index].id,
        ))
        if relation is None:
            db.add(LoginAccountAdvertiserAccount(
                login_account_id=login_accounts[login_index].id,
                advertiser_account_id=accounts[account_index].id,
            ))
    db.flush()
    return accounts, login_accounts


def _seed_stores(db: Session, login_accounts: list[QianchuanLoginAccount]):
    stores = []
    for external_id, name, login_index in DEMO_STORES:
        store = _get_or_create(
            db, Store, {"platform": "QIANCHUAN", "external_store_id": external_id},
            {"store_name": name, "login_account_id": login_accounts[login_index].id,
             "status": "ACTIVE", "is_mock": True},
        )
        # These reserved MOCK stores always belong to their matching demo login identity.
        store.store_name = name
        store.login_account_id = login_accounts[login_index].id
        store.status = "ACTIVE"
        store.is_mock = True
        stores.append(store)
    db.flush()
    return stores


def _seed_products_and_costs(db: Session, stores: list[Store], accounts: list[AdvertiserAccount]):
    from app.services.product_center import sync_store_products

    products_by_external_id = {}
    for store_index, store in enumerate(stores):
        source_rows = []
        for external_id in DEMO_STORE_PRODUCTS[store_index]:
            product_data = next(item for item in DEMO_PRODUCTS if item[0] == external_id)
            _, name, category, _ = product_data
            source_rows.append({
                "external_product_id": external_id,
                "product_name": name,
                "category": category,
                "listing_status": "INACTIVE" if external_id == "MOCK-PRODUCT-006" else "ACTIVE",
                "external_listing_id": f"{store.external_store_id}-{external_id}",
            })
        synced = sync_store_products(db, store.id, source_rows, is_mock=True)
        for _, product in synced:
            products_by_external_id[product.external_product_id] = product

    now = utc_now()
    for external_id, _, _, account_index in DEMO_PRODUCTS:
        product = products_by_external_id.get(external_id)
        if product is None:
            product = db.scalar(select(Product).where(
                Product.platform == "QIANCHUAN",
                Product.external_product_id == external_id,
            ))
        if product is None:
            continue

        association = db.scalar(select(AccountProduct).where(
            AccountProduct.account_id == accounts[account_index].id,
            AccountProduct.product_id == product.id,
        ))
        if association is None:
            db.add(AccountProduct(
                account_id=accounts[account_index].id,
                product_id=product.id,
                status="ACTIVE",
                first_promoted_at=now - timedelta(days=14),
                last_promoted_at=now - timedelta(hours=2),
            ))

        if db.scalar(select(ProductCost.id).where(ProductCost.product_id == product.id).limit(1)) is None:
            db.add(ProductCost(
                product_id=product.id,
                version=1,
                purchase_cost=Decimal("18.00") + Decimal(str(product.id % 5)),
                packaging_cost=Decimal("1.50"),
                shipping_cost=Decimal("3.00"),
                platform_commission_rate=Decimal("0.05000"),
                other_cost=Decimal("0.80"),
                effective_from=now - timedelta(days=30),
                change_reason="Mock 演示初始成本",
            ))
    db.flush()
    return products_by_external_id


def _seed_plans_and_history(db: Session, accounts: list[AdvertiserAccount], products: dict):
    now = utc_now()
    plans = []
    for item in DEMO_PLANS:
        product = products[item["product_external_id"]]
        plan = _get_or_create(
            db, AdPlan, {"account_id": accounts[item["account_index"]].id, "plan_id": item["plan_id"]},
            {
                "plan_name": item["plan_name"],
                "product_name": product.product_name,
                "product_id": product.id,
                "status": item["status"],
                "spend": item["spend"],
                "revenue": item["revenue"],
                "roi": (item["revenue"] / item["spend"]).quantize(Decimal("0.0001")),
                "stat_window": "TODAY",
                "data_updated_at": now,
                "is_mock": True,
            },
        )
        plan.product_id = product.id
        plan.product_name = product.product_name
        plan.is_mock = True
        plans.append(plan)

    db.flush()
    current_bucket = now.replace(minute=0, second=0, microsecond=0)
    for plan in plans:
        for hours_ago, factor in ((2, Decimal("0.72")), (1, Decimal("0.88")), (0, Decimal("1.00"))):
            bucket = current_bucket - timedelta(hours=hours_ago)
            if db.scalar(select(MetricSnapshot.id).where(
                MetricSnapshot.ad_plan_id == plan.id,
                MetricSnapshot.capture_bucket == bucket,
            )) is not None:
                continue
            spend = (Decimal(plan.spend) * factor).quantize(Decimal("0.01"))
            revenue = (Decimal(plan.revenue) * factor).quantize(Decimal("0.01"))
            db.add(MetricSnapshot(
                account_id=plan.account_id,
                ad_plan_id=plan.id,
                plan_id=plan.plan_id,
                stat_window="TODAY",
                spend=spend,
                revenue=revenue,
                roi=(revenue / spend).quantize(Decimal("0.0001")) if spend > 0 else Decimal("0"),
                source_updated_at=now - timedelta(hours=hours_ago),
                captured_at=bucket,
                capture_bucket=bucket,
                quality_status="OK",
                quality_flags=[],
                is_mock=True,
            ))
    db.flush()


def _seed_monitor_rule(db: Session):
    _get_or_create(
        db, MonitorRule, {"name": "默认 ROI 止损规则"},
        {
            "interval_minutes": 10,
            "stat_window": "TODAY",
            "min_spend": Decimal("100"),
            "roi_operator": "LT",
            "roi_threshold": Decimal("1.5"),
            "action_type": "PAUSE",
            "enabled": True,
            "auto_execute": False,
            "data_max_age_minutes": 30,
            "cooldown_minutes": 60,
            "priority": 100,
        },
    )


def seed_demo_data(db: Session) -> None:
    """Idempotently add demo records without deleting or resetting existing data."""
    accounts, login_accounts = _seed_accounts(db)
    stores = _seed_stores(db, login_accounts)
    products = _seed_products_and_costs(db, stores, accounts)
    _seed_plans_and_history(db, accounts, products)
    _seed_monitor_rule(db)
    db.commit()
