from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.products import (
    AccountProductDetailOut,
    AccountProductOut,
    ProductCostCreate,
    ProductCostOut,
    ProductCreate,
    ProductOut,
    ProductStoreDetailOut,
    ProductUpdate,
    StoreCreate,
    StoreOut,
    StoreProductCreate,
    StoreProductDetailOut,
    StoreProductOut,
    StoreUpdate,
)
from app.services import product_center as service

router = APIRouter(tags=["product-center"])


def _raise_domain_error(exc: service.ProductCenterError):
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="数据冲突，请检查外部编号或关联是否重复",
        ) from exc


@router.get("/stores", response_model=list[StoreOut])
def list_stores(
    platform: str | None = None,
    status: str | None = None,
    search: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return service.list_stores(db, platform, status, search, offset, limit)


@router.post("/stores", response_model=StoreOut, status_code=201)
def create_store(payload: StoreCreate, db: Session = Depends(get_db)):
    try:
        row = service.create_store(db, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/stores/{store_id}", response_model=StoreOut)
def get_store(store_id: int, db: Session = Depends(get_db)):
    try:
        return service.get_store(db, store_id)
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.patch("/stores/{store_id}", response_model=StoreOut)
def update_store(store_id: int, payload: StoreUpdate, db: Session = Depends(get_db)):
    if not payload.model_fields_set:
        raise HTTPException(status_code=422, detail="至少提供一个需要更新的字段")
    try:
        row = service.update_store(db, store_id, payload.model_dump(exclude_unset=True))
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.post("/stores/{store_id}/sync-products", response_model=list[StoreProductDetailOut])
def sync_store_products(store_id: int, db: Session = Depends(get_db)):
    try:
        rows = service.sync_mock_store_products(db, store_id)
        _commit(db)
        return [
            {
                **{key: getattr(link, key) for key in (
                    "id", "store_id", "product_id", "external_listing_id",
                    "listing_status", "listed_at", "unlisted_at", "created_at"
                )},
                "product": product,
            }
            for link, product in rows
        ]
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/stores/{store_id}/products", response_model=list[StoreProductDetailOut])
def list_store_products(store_id: int, db: Session = Depends(get_db)):
    try:
        rows = service.list_store_products(db, store_id)
        return [
            {
                **{key: getattr(link, key) for key in (
                    "id", "store_id", "product_id", "external_listing_id",
                    "listing_status", "listed_at", "unlisted_at", "created_at"
                )},
                "product": product,
            }
            for link, product in rows
        ]
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.post(
    "/stores/{store_id}/products/{product_id}",
    response_model=StoreProductOut,
    status_code=201,
)
def link_store_product(
    store_id: int,
    product_id: int,
    payload: StoreProductCreate,
    db: Session = Depends(get_db),
):
    try:
        row = service.link_store_product(db, store_id, product_id, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.delete(
    "/stores/{store_id}/products/{product_id}",
    response_model=StoreProductOut,
)
def unlink_store_product(store_id: int, product_id: int, db: Session = Depends(get_db)):
    try:
        row = service.unlink_store_product(db, store_id, product_id)
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/products", response_model=list[ProductOut])
def list_products(
    platform: str | None = None,
    status: str | None = None,
    store_id: int | None = Query(default=None, ge=1),
    account_id: int | None = Query(default=None, ge=1),
    linked_store_only: bool = False,
    search: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return service.list_products(
        db, platform, status, store_id, account_id, search, offset, limit, linked_store_only
    )


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    try:
        row = service.create_product(db, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    try:
        return service.get_product(db, product_id)
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    if not payload.model_fields_set:
        raise HTTPException(status_code=422, detail="至少提供一个需要更新的字段")
    try:
        row = service.update_product(
            db,
            product_id,
            payload.model_dump(exclude_unset=True),
        )
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get(
    "/products/{product_id}/stores",
    response_model=list[ProductStoreDetailOut],
)
def list_product_stores(product_id: int, db: Session = Depends(get_db)):
    try:
        rows = service.list_product_stores(db, product_id)
        return [
            {
                **{key: getattr(link, key) for key in (
                    "id", "store_id", "product_id", "external_listing_id",
                    "listing_status", "listed_at", "unlisted_at", "created_at"
                )},
                "store": store,
            }
            for link, store in rows
        ]
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.get(
    "/products/{product_id}/accounts",
    response_model=list[AccountProductDetailOut],
)
def list_product_accounts(product_id: int, db: Session = Depends(get_db)):
    try:
        rows = service.list_product_accounts(db, product_id)
        return [
            {
                **{key: getattr(link, key) for key in (
                    "id", "account_id", "product_id", "status",
                    "first_promoted_at", "last_promoted_at", "created_at"
                )},
                "account": account,
            }
            for link, account in rows
        ]
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.post(
    "/products/{product_id}/accounts/{account_id}",
    response_model=AccountProductOut,
    status_code=201,
)
def link_product_account(product_id: int, account_id: int, db: Session = Depends(get_db)):
    try:
        row = service.link_product_account(db, product_id, account_id)
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.delete(
    "/products/{product_id}/accounts/{account_id}",
    response_model=AccountProductOut,
)
def unlink_product_account(product_id: int, account_id: int, db: Session = Depends(get_db)):
    try:
        row = service.unlink_product_account(db, product_id, account_id)
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/products/{product_id}/costs", response_model=list[ProductCostOut])
def list_product_costs(
    product_id: int,
    effective_at: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
):
    try:
        return service.list_product_costs(db, product_id, effective_at)
    except service.ProductCenterError as exc:
        _raise_domain_error(exc)


@router.post(
    "/products/{product_id}/costs",
    response_model=ProductCostOut,
    status_code=201,
)
def create_product_cost(
    product_id: int,
    payload: ProductCostCreate,
    db: Session = Depends(get_db),
):
    try:
        row = service.create_product_cost(db, product_id, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.ProductCenterError as exc:
        db.rollback()
        _raise_domain_error(exc)
