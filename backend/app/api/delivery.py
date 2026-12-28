"""Delivery strategy management endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.delivery import (
    DeliveryStrategyCreate,
    DeliveryStrategyOut,
    DeliveryStrategyProductCreate,
    DeliveryStrategyProductOut,
    DeliveryStrategyProductUpdate,
    DeliveryStrategyStatusUpdate,
    DeliveryStrategyUpdate,
)
from app.services import delivery_strategy as service

router = APIRouter(prefix="/delivery/strategies", tags=["delivery-center"])


def _raise_domain_error(exc: service.DeliveryStrategyError):
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="数据冲突，请检查策略或商品关联是否重复") from exc


@router.get("", response_model=list[DeliveryStrategyOut])
def list_strategies(
    account_id: int | None = Query(default=None, ge=1),
    status: str | None = None,
    decision_mode: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return service.list_strategies(db, account_id, status, decision_mode, offset, limit)


@router.post("", response_model=DeliveryStrategyOut, status_code=201)
def create_strategy(payload: DeliveryStrategyCreate, db: Session = Depends(get_db)):
    try:
        row = service.create_strategy(db, payload.model_dump())
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get("/{strategy_id}", response_model=DeliveryStrategyOut)
def get_strategy(strategy_id: int, db: Session = Depends(get_db)):
    try:
        return service.get_strategy(db, strategy_id)
    except service.DeliveryStrategyError as exc:
        _raise_domain_error(exc)


@router.patch("/{strategy_id}", response_model=DeliveryStrategyOut)
def update_strategy(
    strategy_id: int,
    payload: DeliveryStrategyUpdate,
    db: Session = Depends(get_db),
):
    try:
        row = service.update_strategy(
            db, strategy_id, payload.model_dump(exclude_unset=True)
        )
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.patch("/{strategy_id}/status", response_model=DeliveryStrategyOut)
def change_strategy_status(
    strategy_id: int,
    payload: DeliveryStrategyStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        row = service.change_strategy_status(db, strategy_id, payload.status)
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.delete("/{strategy_id}")
def delete_strategy(strategy_id: int, db: Session = Depends(get_db)):
    try:
        service.delete_strategy(db, strategy_id)
        _commit(db)
        return {"deleted": True}
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.get(
    "/{strategy_id}/products", response_model=list[DeliveryStrategyProductOut]
)
def list_strategy_products(strategy_id: int, db: Session = Depends(get_db)):
    try:
        return service.list_strategy_products(db, strategy_id)
    except service.DeliveryStrategyError as exc:
        _raise_domain_error(exc)


@router.post(
    "/{strategy_id}/products",
    response_model=DeliveryStrategyProductOut,
    status_code=201,
)
def add_strategy_product(
    strategy_id: int,
    payload: DeliveryStrategyProductCreate,
    db: Session = Depends(get_db),
):
    try:
        row = service.add_strategy_product(
            db, strategy_id, payload.model_dump()
        )
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.patch(
    "/{strategy_id}/products/{strategy_product_id}",
    response_model=DeliveryStrategyProductOut,
)
def update_strategy_product(
    strategy_id: int,
    strategy_product_id: int,
    payload: DeliveryStrategyProductUpdate,
    db: Session = Depends(get_db),
):
    try:
        row = service.update_strategy_product(
            db,
            strategy_id,
            strategy_product_id,
            payload.model_dump(exclude_unset=True),
        )
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)


@router.delete(
    "/{strategy_id}/products/{strategy_product_id}",
    response_model=DeliveryStrategyProductOut,
)
def remove_strategy_product(
    strategy_id: int,
    strategy_product_id: int,
    db: Session = Depends(get_db),
):
    try:
        row = service.remove_strategy_product(
            db, strategy_id, strategy_product_id
        )
        _commit(db)
        db.refresh(row)
        return row
    except service.DeliveryStrategyError as exc:
        db.rollback()
        _raise_domain_error(exc)
