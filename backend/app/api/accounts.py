from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import (
    AdvertiserAccount, LoginAccountAdvertiserAccount, QianchuanLoginAccount, Store,
)
from app.schemas.accounts import (
    AccountCreate, AccountOut, AccountUpdate, AvailableStoreOut, LoginAccountCreate,
    LoginAccountOut, LoginAccountStoreOut, LoginAccountUpdate, StoreBindRequest,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="账号标识重复或关联已存在") from exc


def _login_account_or_404(db: Session, login_account_id: int) -> QianchuanLoginAccount:
    row = db.get(QianchuanLoginAccount, login_account_id)
    if row is None:
        raise HTTPException(status_code=404, detail="千川登录账号不存在")
    return row


@router.get("/stores", response_model=list[LoginAccountStoreOut])
def list_account_stores(db: Session = Depends(get_db)):
    return db.scalars(select(Store).order_by(Store.id.desc())).all()


@router.get("", response_model=list[AccountOut])
def list_accounts(db: Session = Depends(get_db)):
    return db.scalars(select(AdvertiserAccount).order_by(AdvertiserAccount.id)).all()


@router.post("", response_model=AccountOut, status_code=201)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)):
    row = AdvertiserAccount(**payload.model_dump())
    db.add(row)
    _commit(db)
    db.refresh(row)
    return row


@router.patch("/{account_id}", response_model=AccountOut)
def update_account(account_id: int, payload: AccountUpdate, db: Session = Depends(get_db)):
    row = db.get(AdvertiserAccount, account_id)
    if row is None:
        raise HTTPException(status_code=404, detail="千川广告账户不存在")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    _commit(db)
    db.refresh(row)
    return row


@router.get("/login-accounts", response_model=list[LoginAccountOut])
def list_login_accounts(db: Session = Depends(get_db)):
    return db.scalars(
        select(QianchuanLoginAccount).order_by(QianchuanLoginAccount.id.desc())
    ).all()


@router.post("/login-accounts", response_model=LoginAccountOut, status_code=201)
def create_login_account(payload: LoginAccountCreate, db: Session = Depends(get_db)):
    row = QianchuanLoginAccount(**payload.model_dump())
    db.add(row)
    _commit(db)
    db.refresh(row)
    return row


@router.patch("/login-accounts/{login_account_id}", response_model=LoginAccountOut)
def update_login_account(
    login_account_id: int,
    payload: LoginAccountUpdate,
    db: Session = Depends(get_db),
):
    row = _login_account_or_404(db, login_account_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    _commit(db)
    db.refresh(row)
    return row


@router.get(
    "/login-accounts/{login_account_id}/advertiser-accounts",
    response_model=list[AccountOut],
)
def list_login_account_advertiser_accounts(
    login_account_id: int,
    db: Session = Depends(get_db),
):
    _login_account_or_404(db, login_account_id)
    return db.scalars(
        select(AdvertiserAccount)
        .join(
            LoginAccountAdvertiserAccount,
            LoginAccountAdvertiserAccount.advertiser_account_id == AdvertiserAccount.id,
        )
        .where(LoginAccountAdvertiserAccount.login_account_id == login_account_id)
        .order_by(AdvertiserAccount.id)
    ).all()


@router.post(
    "/login-accounts/{login_account_id}/advertiser-accounts/{advertiser_account_id}",
    status_code=204,
)
def link_login_account_advertiser_account(
    login_account_id: int,
    advertiser_account_id: int,
    db: Session = Depends(get_db),
):
    login_account = _login_account_or_404(db, login_account_id)
    advertiser_account = db.get(AdvertiserAccount, advertiser_account_id)
    if advertiser_account is None:
        raise HTTPException(status_code=404, detail="千川广告账户不存在")
    if login_account.status != "ACTIVE" or advertiser_account.status != "ACTIVE":
        raise HTTPException(status_code=422, detail="停用状态的账号不能建立关联")
    db.add(LoginAccountAdvertiserAccount(
        login_account_id=login_account_id,
        advertiser_account_id=advertiser_account_id,
    ))
    _commit(db)
    return None


@router.delete(
    "/login-accounts/{login_account_id}/advertiser-accounts/{advertiser_account_id}",
    status_code=204,
)
def unlink_login_account_advertiser_account(
    login_account_id: int,
    advertiser_account_id: int,
    db: Session = Depends(get_db),
):
    _login_account_or_404(db, login_account_id)
    row = db.scalar(select(LoginAccountAdvertiserAccount).where(
        LoginAccountAdvertiserAccount.login_account_id == login_account_id,
        LoginAccountAdvertiserAccount.advertiser_account_id == advertiser_account_id,
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="登录账号与广告账户关联不存在")
    db.delete(row)
    _commit(db)
    return None


@router.get(
    "/login-accounts/{login_account_id}/stores",
    response_model=list[LoginAccountStoreOut],
)
def list_login_account_stores(login_account_id: int, db: Session = Depends(get_db)):
    _login_account_or_404(db, login_account_id)
    return db.scalars(
        select(Store).where(Store.login_account_id == login_account_id).order_by(Store.id)
    ).all()


@router.get(
    "/login-accounts/{login_account_id}/available-stores",
    response_model=list[AvailableStoreOut],
)
def list_available_login_account_stores(
    login_account_id: int,
    db: Session = Depends(get_db),
):
    login_account = _login_account_or_404(db, login_account_id)
    if login_account.status != "ACTIVE":
        raise HTTPException(status_code=422, detail="停用状态的登录账号不能获取店铺")
    if not login_account.is_mock:
        if login_account.authorization_status != "AUTHORIZED":
            raise HTTPException(status_code=403, detail="请先完成官方 OAuth 授权")
        raise HTTPException(status_code=501, detail="官方店铺读取接口尚未接入")
    candidates = [
        {
            "external_store_id": f"MOCK-{login_account.id}-STORE-001",
            "store_name": f"{login_account.display_name} · 模拟抖音店铺 A",
            "platform": "QIANCHUAN",
            "status": "ACTIVE",
            "is_mock": True,
        },
        {
            "external_store_id": f"MOCK-{login_account.id}-STORE-002",
            "store_name": f"{login_account.display_name} · 模拟抖音店铺 B",
            "platform": "QIANCHUAN",
            "status": "ACTIVE",
            "is_mock": True,
        },
    ]
    existing = {
        row.external_store_id: row
        for row in db.scalars(
            select(Store).where(
                Store.platform == login_account.platform,
                Store.external_store_id.in_([item["external_store_id"] for item in candidates]),
            )
        ).all()
    }
    return [
        {
            **item,
            "already_bound": (
                existing[item["external_store_id"]].login_account_id == login_account.id
                if item["external_store_id"] in existing else False
            ),
            "bound_elsewhere": (
                existing[item["external_store_id"]].login_account_id not in (None, login_account.id)
                if item["external_store_id"] in existing else False
            ),
        }
        for item in candidates
    ]


@router.post(
    "/login-accounts/{login_account_id}/stores/bind",
    response_model=LoginAccountStoreOut,
    status_code=201,
)
def bind_discovered_store(
    login_account_id: int,
    payload: StoreBindRequest,
    db: Session = Depends(get_db),
):
    login_account = _login_account_or_404(db, login_account_id)
    if login_account.status != "ACTIVE":
        raise HTTPException(status_code=422, detail="停用状态的登录账号不能绑定店铺")
    if not login_account.is_mock:
        if login_account.authorization_status != "AUTHORIZED":
            raise HTTPException(status_code=403, detail="请先完成官方 OAuth 授权")
        raise HTTPException(status_code=501, detail="官方店铺绑定接口尚未接入")
    allowed_store_ids = {
        f"MOCK-{login_account.id}-STORE-001",
        f"MOCK-{login_account.id}-STORE-002",
    }
    if payload.external_store_id not in allowed_store_ids:
        raise HTTPException(status_code=422, detail="只能绑定当前登录账号获取到的店铺")
    store = db.scalar(select(Store).where(
        Store.platform == login_account.platform,
        Store.external_store_id == payload.external_store_id,
    ))
    if store is not None and store.login_account_id not in (None, login_account_id):
        raise HTTPException(status_code=409, detail="该店铺已绑定其他登录账号")
    if store is None:
        store = Store(
            platform=login_account.platform,
            external_store_id=payload.external_store_id,
            store_name=payload.store_name,
            status="ACTIVE",
            is_mock=True,
        )
        db.add(store)
    else:
        store.store_name = payload.store_name
        store.status = "ACTIVE"
        store.is_mock = login_account.is_mock
    store.login_account_id = login_account_id
    _commit(db)
    db.refresh(store)
    return store


@router.post(
    "/login-accounts/{login_account_id}/stores/{store_id}",
    status_code=204,
)
def link_login_account_store(login_account_id: int, store_id: int, db: Session = Depends(get_db)):
    login_account = _login_account_or_404(db, login_account_id)
    store = db.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="店铺不存在")
    if login_account.status != "ACTIVE" or store.status != "ACTIVE":
        raise HTTPException(status_code=422, detail="停用状态的账号或店铺不能建立关联")
    if store.login_account_id not in (None, login_account_id):
        raise HTTPException(status_code=409, detail="该店铺已归属其他千川登录账号")
    store.login_account_id = login_account_id
    _commit(db)
    return None


@router.delete(
    "/login-accounts/{login_account_id}/stores/{store_id}",
    status_code=204,
)
def unlink_login_account_store(login_account_id: int, store_id: int, db: Session = Depends(get_db)):
    _login_account_or_404(db, login_account_id)
    store = db.get(Store, store_id)
    if store is None or store.login_account_id != login_account_id:
        raise HTTPException(status_code=404, detail="该店铺不属于此千川登录账号")
    store.login_account_id = None
    _commit(db)
    return None
