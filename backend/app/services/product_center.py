"""Business operations for stores, products, associations, and cost history."""
from datetime import datetime, timezone
from app.core.time import utc_now
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccountProduct, AdvertiserAccount, Product, ProductCost, Store, StoreProduct


class ProductCenterError(Exception):
    status_code = 400


class ResourceNotFound(ProductCenterError):
    status_code = 404


class ResourceConflict(ProductCenterError):
    status_code = 409


class InvalidResourceState(ProductCenterError):
    status_code = 422


def utc_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def get_store(db: Session, store_id: int) -> Store:
    row = db.get(Store, store_id)
    if row is None:
        raise ResourceNotFound("店铺不存在")
    return row


def list_stores(db: Session, platform: str | None = None, status: str | None = None,
                search: str | None = None, offset: int = 0, limit: int = 50) -> list[Store]:
    query = select(Store).order_by(Store.id.desc()).offset(offset).limit(limit)
    if platform:
        query = query.where(Store.platform == platform.upper())
    if status:
        query = query.where(Store.status == status.upper())
    if search:
        keyword = f"%{search.strip()}%"
        query = query.where((Store.store_name.ilike(keyword)) | (Store.external_store_id.ilike(keyword)))
    return list(db.scalars(query).all())


def create_store(db: Session, values: dict) -> Store:
    row = Store(**values)
    db.add(row)
    return row


def update_store(db: Session, store_id: int, values: dict) -> Store:
    row = get_store(db, store_id)
    for key, value in values.items():
        if value is not None:
            setattr(row, key, value)
    return row


def get_product(db: Session, product_id: int) -> Product:
    row = db.get(Product, product_id)
    if row is None:
        raise ResourceNotFound("商品不存在")
    return row


def list_products(db: Session, platform: str | None = None, status: str | None = None,
                  store_id: int | None = None, account_id: int | None = None,
                  search: str | None = None, offset: int = 0, limit: int = 50,
                  linked_store_only: bool = False) -> list[Product]:
    query = select(Product).order_by(Product.id.desc()).offset(offset).limit(limit)
    if platform:
        query = query.where(Product.platform == platform.upper())
    if status:
        query = query.where(Product.status == status.upper())
    if store_id is not None:
        query = query.where(Product.id.in_(
            select(StoreProduct.product_id).where(
                StoreProduct.store_id == store_id, StoreProduct.listing_status == "ACTIVE"
            )
        ))
    if account_id is not None:
        query = query.where(Product.id.in_(
            select(AccountProduct.product_id).where(
                AccountProduct.account_id == account_id, AccountProduct.status == "ACTIVE"
            )
        ))
    if linked_store_only:
        query = query.where(Product.id.in_(
            select(StoreProduct.product_id)
            .join(Store, Store.id == StoreProduct.store_id)
            .where(Store.login_account_id.is_not(None))
        ))
    if search:
        keyword = f"%{search.strip()}%"
        query = query.where(
            (Product.product_name.ilike(keyword))
            | (Product.external_product_id.ilike(keyword))
            | (Product.product_code.ilike(keyword))
        )
    return list(db.scalars(query).all())


def create_product(db: Session, values: dict) -> Product:
    row = Product(**values)
    db.add(row)
    return row


def update_product(db: Session, product_id: int, values: dict) -> Product:
    row = get_product(db, product_id)
    for key, value in values.items():
        if key in {"product_name", "product_code", "category", "status", "cover_image_url"}:
            setattr(row, key, value)
    return row


def sync_store_products(
    db: Session,
    store_id: int,
    source_products: list[dict],
    *,
    is_mock: bool,
) -> list[tuple[StoreProduct, Product]]:
    """Idempotently apply a complete product-list snapshot from a store.

    Product identity is platform + external product ID. Listing state belongs to
    the store-product relation, because the same product may have different
    listing states in different stores.
    """
    store = get_store(db, store_id)
    if store.login_account_id is None:
        raise InvalidResourceState("请先将店铺绑定到千川登录账号")
    if store.status != "ACTIVE":
        raise InvalidResourceState("停用店铺不能同步商品")
    if not is_mock and store.is_mock:
        raise InvalidResourceState("Mock 店铺不能写入真实平台商品数据")

    normalized: dict[str, dict] = {}
    for source in source_products:
        external_id = str(source.get("external_product_id") or "").strip()
        name = str(source.get("product_name") or "").strip()
        listing_status = str(source.get("listing_status") or "").upper()
        if not external_id or not name:
            raise InvalidResourceState("平台商品数据缺少商品 ID 或商品名称")
        if listing_status not in {"ACTIVE", "INACTIVE"}:
            raise InvalidResourceState(f"商品 {external_id} 的上下架状态无效")
        if external_id in normalized:
            raise ResourceConflict(f"本次同步包含重复商品 ID：{external_id}")
        normalized[external_id] = {**source, "external_product_id": external_id,
                                   "product_name": name, "listing_status": listing_status}

    now = utc_now()
    existing_links = list(db.scalars(
        select(StoreProduct).where(StoreProduct.store_id == store.id)
    ).all())
    links_by_product = {row.product_id: row for row in existing_links}
    synced: list[tuple[StoreProduct, Product]] = []
    seen_product_ids: set[int] = set()

    for source in normalized.values():
        product = db.scalar(select(Product).where(
            Product.platform == store.platform,
            Product.external_product_id == source["external_product_id"],
        ).with_for_update())
        if product is None:
            product = Product(
                platform=store.platform,
                external_product_id=source["external_product_id"],
                product_name=source["product_name"],
                category=source.get("category"),
                cover_image_url=source.get("cover_image_url"),
                status="ACTIVE",
                is_mock=is_mock,
            )
            db.add(product)
            db.flush()
        else:
            product.product_name = source["product_name"]
            product.category = source.get("category")
            product.cover_image_url = source.get("cover_image_url")
            product.is_mock = is_mock

        link = links_by_product.get(product.id)
        if link is None:
            link = StoreProduct(
                store_id=store.id,
                product_id=product.id,
                external_listing_id=source.get("external_listing_id") or source["external_product_id"],
                listing_status=source["listing_status"],
                listed_at=now if source["listing_status"] == "ACTIVE" else None,
                unlisted_at=now if source["listing_status"] == "INACTIVE" else None,
            )
            db.add(link)
        else:
            previous_status = link.listing_status
            link.external_listing_id = source.get("external_listing_id") or source["external_product_id"]
            if previous_status != source["listing_status"]:
                link.listed_at = now if source["listing_status"] == "ACTIVE" else link.listed_at
                link.unlisted_at = now if source["listing_status"] == "INACTIVE" else None
            link.listing_status = source["listing_status"]
        seen_product_ids.add(product.id)
        synced.append((link, product))

    # A complete platform snapshot is authoritative for this store. Products
    # omitted from it are no longer listed here; history and cost data remain.
    for link in existing_links:
        if link.product_id not in seen_product_ids and link.listing_status == "ACTIVE":
            link.listing_status = "INACTIVE"
            link.unlisted_at = now

    db.flush()
    return synced


def sync_mock_store_products(db: Session, store_id: int) -> list[tuple[StoreProduct, Product]]:
    """Synchronize clearly-marked demo products for a Mock store."""
    store = get_store(db, store_id)
    if not store.is_mock:
        raise InvalidResourceState("真实店铺商品同步接口尚未接入，当前不会伪造平台数据")
    source_products = [
        {
            "external_product_id": f"MOCK-{store.id}-PRODUCT-001",
            "product_name": f"{store.store_name} · 模拟商品 001",
            "category": "演示商品",
            "listing_status": "ACTIVE",
        },
        {
            "external_product_id": f"MOCK-{store.id}-PRODUCT-002",
            "product_name": f"{store.store_name} · 模拟商品 002",
            "category": "演示商品",
            "listing_status": "INACTIVE",
        },
    ]
    return sync_store_products(db, store_id, source_products, is_mock=True)

def list_store_products(db: Session, store_id: int):
    get_store(db, store_id)
    return db.execute(
        select(StoreProduct, Product)
        .join(Product, Product.id == StoreProduct.product_id)
        .where(StoreProduct.store_id == store_id)
        .order_by(StoreProduct.id.desc())
    ).all()


def list_product_stores(db: Session, product_id: int):
    get_product(db, product_id)
    return db.execute(
        select(StoreProduct, Store)
        .join(Store, Store.id == StoreProduct.store_id)
        .where(StoreProduct.product_id == product_id)
        .order_by(StoreProduct.id.desc())
    ).all()


def link_store_product(db: Session, store_id: int, product_id: int, values: dict) -> StoreProduct:
    store = get_store(db, store_id)
    product = get_product(db, product_id)
    if store.status != "ACTIVE":
        raise InvalidResourceState("停用店铺不能新增商品关联")
    if product.status != "ACTIVE":
        raise InvalidResourceState("停用商品不能新增店铺关联")
    row = db.scalar(
        select(StoreProduct)
        .where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id)
        .with_for_update()
    )
    listed_at = utc_naive(values.get("listed_at")) or datetime.now(timezone.utc).replace(tzinfo=None)
    if row is not None:
        if row.listing_status == "ACTIVE":
            raise ResourceConflict("该商品已关联此店铺")
        row.external_listing_id = values.get("external_listing_id") or row.external_listing_id
        row.listing_status = "ACTIVE"
        row.listed_at = listed_at
        row.unlisted_at = None
    else:
        row = StoreProduct(
            store_id=store_id, product_id=product_id,
            external_listing_id=values.get("external_listing_id"),
            listing_status="ACTIVE", listed_at=listed_at,
        )
        db.add(row)
    return row


def unlink_store_product(db: Session, store_id: int, product_id: int) -> StoreProduct:
    row = db.scalar(
        select(StoreProduct)
        .where(StoreProduct.store_id == store_id, StoreProduct.product_id == product_id)
        .with_for_update()
    )
    if row is None:
        raise ResourceNotFound("店铺商品关联不存在")
    if row.listing_status == "ACTIVE":
        row.listing_status = "INACTIVE"
        row.unlisted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    return row


def list_product_accounts(db: Session, product_id: int):
    get_product(db, product_id)
    return db.execute(
        select(AccountProduct, AdvertiserAccount)
        .join(AdvertiserAccount, AdvertiserAccount.id == AccountProduct.account_id)
        .where(AccountProduct.product_id == product_id)
        .order_by(AccountProduct.id.desc())
    ).all()


def link_product_account(db: Session, product_id: int, account_id: int) -> AccountProduct:
    product = get_product(db, product_id)
    account = db.get(AdvertiserAccount, account_id)
    if account is None:
        raise ResourceNotFound("广告账户不存在")
    if product.status != "ACTIVE":
        raise InvalidResourceState("停用商品不能关联广告账户")
    if account.status != "ACTIVE":
        raise InvalidResourceState("停用广告账户不能关联商品")
    row = db.scalar(
        select(AccountProduct)
        .where(AccountProduct.product_id == product_id, AccountProduct.account_id == account_id)
        .with_for_update()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if row is not None:
        if row.status == "ACTIVE":
            raise ResourceConflict("该商品已关联此广告账户")
        row.status = "ACTIVE"
        row.last_promoted_at = now
    else:
        row = AccountProduct(
            product_id=product_id, account_id=account_id, status="ACTIVE",
            first_promoted_at=now, last_promoted_at=now,
        )
        db.add(row)
    return row


def unlink_product_account(db: Session, product_id: int, account_id: int) -> AccountProduct:
    row = db.scalar(
        select(AccountProduct)
        .where(AccountProduct.product_id == product_id, AccountProduct.account_id == account_id)
        .with_for_update()
    )
    if row is None:
        raise ResourceNotFound("商品与广告账户关联不存在")
    row.status = "INACTIVE"
    return row


def list_product_costs(db: Session, product_id: int,
                       effective_at: datetime | None = None) -> list[ProductCost]:
    get_product(db, product_id)
    query = select(ProductCost).where(ProductCost.product_id == product_id)
    if effective_at is not None:
        moment = utc_naive(effective_at)
        query = query.where(
            ProductCost.effective_from <= moment,
            (ProductCost.effective_to.is_(None)) | (ProductCost.effective_to > moment),
        )
    return list(db.scalars(query.order_by(ProductCost.version.desc())).all())


def create_product_cost(db: Session, product_id: int, values: dict) -> ProductCost:
    # Lock the parent product to serialize version allocation and period checks on MySQL.
    product = db.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        raise ResourceNotFound("商品不存在")
    start = utc_naive(values["effective_from"])
    end = utc_naive(values.get("effective_to"))
    if end is not None and end <= start:
        raise InvalidResourceState("成本有效期结束时间必须晚于开始时间")

    existing = list(db.scalars(
        select(ProductCost).where(ProductCost.product_id == product_id)
        .order_by(ProductCost.effective_from.asc()).with_for_update()
    ).all())

    # A chronological successor closes the previous open-ended version.
    for previous in existing:
        if previous.effective_to is None and start > previous.effective_from:
            previous.effective_to = start

    for previous in existing:
        previous_end = previous.effective_to
        overlaps = (previous_end is None or start < previous_end) and (
            end is None or previous.effective_from < end
        )
        if overlaps:
            raise ResourceConflict(
                f"成本有效期与已有版本 v{previous.version} 重叠，请调整有效期"
            )

    next_version = max((item.version for item in existing), default=0) + 1
    row = ProductCost(
        product_id=product_id,
        version=next_version,
        purchase_cost=values.get("purchase_cost", Decimal("0.00")),
        packaging_cost=values.get("packaging_cost", Decimal("0.00")),
        shipping_cost=values.get("shipping_cost", Decimal("0.00")),
        platform_commission_rate=values.get("platform_commission_rate", Decimal("0.00000")),
        other_cost=values.get("other_cost", Decimal("0.00")),
        effective_from=start,
        effective_to=end,
        change_reason=values.get("change_reason"),
    )
    db.add(row)
    return row
