"""Магазини: список для оператора, картка магазину, профіль для самого магазину"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..deps import CurrentUser, get_db, require_merchant, require_operator
from ..models import Merchant, MerchantSummaryView, Tariff
from ..schemas import (MerchantContactsIn, MerchantDetail, MerchantListItem, MerchantShort,
                       MerchantUpdateIn)

router = APIRouter(prefix="/api/merchants", tags=["Магазини"])

CONTACT_FIELDS = ("website", "contact_name", "phone", "email")


def _load_merchant(db: Session, merchant_id: int) -> Merchant:
    merchant = db.scalar(
        select(Merchant).options(selectinload(Merchant.tariff)).where(Merchant.merchant_id == merchant_id)
    )
    if merchant is None:
        raise HTTPException(status_code=404, detail="Магазин не знайдено")
    return merchant


@router.get("/short", response_model=list[MerchantShort])
def merchants_short(user: CurrentUser = Depends(require_operator), db: Session = Depends(get_db)):
    return db.scalars(select(Merchant).order_by(Merchant.name)).all()


@router.get("", response_model=list[MerchantListItem])
def list_merchants(user: CurrentUser = Depends(require_operator), db: Session = Depends(get_db)):
    rows = db.execute(
        select(MerchantSummaryView, Merchant.website, Merchant.is_active)
        .join(Merchant, Merchant.merchant_id == MerchantSummaryView.merchant_id)
        .order_by(MerchantSummaryView.turnover.desc())
    ).all()
    return [
        MerchantListItem(
            merchant_id=s.merchant_id, name=s.merchant_name, website=website,
            tariff_name=s.tariff_name, is_active=is_active, total_count=s.total_count,
            turnover=s.turnover, decline_rate=s.decline_rate, refund_amount=s.refund_amount,
        )
        for s, website, is_active in rows
    ]


@router.get("/me", response_model=MerchantDetail)
def my_merchant(user: CurrentUser = Depends(require_merchant), db: Session = Depends(get_db)):
    return _load_merchant(db, user.merchant_id)


@router.patch("/me", response_model=MerchantDetail)
def update_my_contacts(
    data: MerchantContactsIn,
    user: CurrentUser = Depends(require_merchant),
    db: Session = Depends(get_db),
):
    # роль pf_merchant має право UPDATE тільки на ці чотири колонки
    merchant = _load_merchant(db, user.merchant_id)
    for field in CONTACT_FIELDS:
        setattr(merchant, field, getattr(data, field) or None)
    db.commit()
    return merchant


@router.get("/{merchant_id}", response_model=MerchantDetail)
def get_merchant(merchant_id: int, user: CurrentUser = Depends(require_operator), db: Session = Depends(get_db)):
    return _load_merchant(db, merchant_id)


@router.patch("/{merchant_id}", response_model=MerchantDetail)
def update_merchant(
    merchant_id: int,
    data: MerchantUpdateIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    merchant = _load_merchant(db, merchant_id)
    for field in CONTACT_FIELDS:
        setattr(merchant, field, getattr(data, field) or None)
    if data.is_active is not None:
        merchant.is_active = data.is_active
    if data.tariff_id is not None and data.tariff_id != merchant.tariff_id:
        tariff = db.get(Tariff, data.tariff_id)
        if tariff is None:
            raise HTTPException(status_code=400, detail="Тариф не знайдено")
        merchant.tariff = tariff
    db.commit()
    return merchant
