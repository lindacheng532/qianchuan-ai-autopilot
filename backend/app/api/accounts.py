from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import (
    AdvertiserAccount, LoginAccountAdvertiserAccount, QianchuanLoginAccount, Store,
)
from app.schemas.accounts import (
    AccountCreate, AccountOut, AccountUpdate, LoginAccountCreate, LoginAccountOut,
    LoginAccountStoreOut, LoginAccountUpdate,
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
