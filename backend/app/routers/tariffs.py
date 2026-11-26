"""Тарифи комісії PayFlow"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_db, require_operator
from ..models import Merchant, Tariff
from ..schemas import TariffListItem, TariffOut, TariffUpdateIn

router = APIRouter(prefix="/api/tariffs", tags=["Тарифи"])


@router.get("", response_model=list[TariffListItem])
def list_tariffs(user: CurrentUser = Depends(require_operator), db: Session = Depends(get_db)):
    merchants_count = (
        select(func.count())
        .where(Merchant.tariff_id == Tariff.tariff_id)
        .correlate(Tariff)
        .scalar_subquery()
    )
    rows = db.execute(select(Tariff, merchants_count).order_by(Tariff.tariff_id)).all()
    return [
        TariffListItem(**TariffOut.model_validate(tariff).model_dump(), merchants_count=count)
        for tariff, count in rows
    ]


@router.patch("/{tariff_id}", response_model=TariffOut)
def update_tariff(
    tariff_id: int,
    data: TariffUpdateIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    # нові умови діють тільки для нових платежів: комісія старих вже збережена в payment.fee
    tariff = db.get(Tariff, tariff_id)
    if tariff is None:
        raise HTTPException(status_code=404, detail="Тариф не знайдено")
    tariff.percent_fee = data.percent_fee
    tariff.fixed_fee = data.fixed_fee
    tariff.min_fee = data.min_fee
    tariff.is_active = data.is_active
    db.commit()
    return tariff
