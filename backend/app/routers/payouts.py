"""Виплати магазинам"""

from datetime import timedelta

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_current_user, get_db, require_operator
from ..models import Merchant, Payout, PayoutItem
from ..schemas import (PayoutGenerateIn, PayoutGenerateOut, PayoutItemOut, PayoutPage,
                       PayoutStatus, PayoutStatusIn)

router = APIRouter(prefix="/api/payouts", tags=["Виплати"])

# дозволені зміни статусу виплати
NEXT_STATUS = {"created": "sent", "sent": "paid"}


def _payout_query():
    payments_count = (
        select(func.count())
        .where(PayoutItem.payout_id == Payout.payout_id)
        .correlate(Payout)
        .scalar_subquery()
    )
    return (
        select(Payout, Merchant.name, payments_count)
        .join(Merchant, Merchant.merchant_id == Payout.merchant_id)
    )


def _to_out(payout: Payout, merchant_name: str, payments_count: int) -> PayoutItemOut:
    return PayoutItemOut(
        payout_id=payout.payout_id, merchant_id=payout.merchant_id, merchant_name=merchant_name,
        period_from=payout.period_from, period_to=payout.period_to,
        gross_amount=payout.gross_amount, fee_amount=payout.fee_amount,
        refund_amount=payout.refund_amount, net_amount=payout.net_amount,
        status=payout.status, created_at=payout.created_at, payments_count=payments_count,
    )


@router.get("", response_model=PayoutPage)
def list_payouts(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    merchant_id: int | None = None,
    status: PayoutStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    conditions = []
    if user.role == "merchant":
        conditions.append(Payout.merchant_id == user.merchant_id)
    elif merchant_id is not None:
        conditions.append(Payout.merchant_id == merchant_id)
    if status:
        conditions.append(Payout.status == status)

    total = db.scalar(select(func.count()).select_from(Payout).where(*conditions))
    rows = db.execute(
        _payout_query().where(*conditions)
        .order_by(Payout.period_from.desc(), Merchant.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PayoutPage(items=[_to_out(*row) for row in rows], total=total, page=page, page_size=page_size)


@router.get("/{payout_id}", response_model=PayoutItemOut)
def get_payout(
    payout_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.execute(_payout_query().where(Payout.payout_id == payout_id)).first()
    if row is None or (user.role == "merchant" and row[0].merchant_id != user.merchant_id):
        raise HTTPException(status_code=404, detail="Виплату не знайдено")
    return _to_out(*row)


@router.post("/generate", response_model=PayoutGenerateOut)
def generate_payouts(
    data: PayoutGenerateIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Формує виплати за календарний місяць: для одного магазину або для всіх активних"""
    period_from = data.month.replace(day=1)
    period_to = (period_from + timedelta(days=32)).replace(day=1) - timedelta(days=1)

    if data.merchant_id is not None:
        merchant_ids = [data.merchant_id]
    else:
        merchant_ids = db.scalars(select(Merchant.merchant_id).where(Merchant.is_active)).all()

    created = skipped = 0
    last_error = None
    for merchant_id in merchant_ids:
        try:
            # кожен магазин у своїй точці збереження: помилка одного не скасує інших
            with db.begin_nested():
                db.execute(select(func.create_payout(merchant_id, period_from, period_to, user.user_id)))
            created += 1
        except DBAPIError as exc:
            if not isinstance(exc.orig, (psycopg.errors.RaiseException, psycopg.errors.UniqueViolation)):
                raise
            skipped += 1
            last_error = exc
    db.commit()

    # якщо формували для одного магазину і не вийшло, показуємо причину
    if data.merchant_id is not None and created == 0 and last_error is not None:
        raise last_error
    return PayoutGenerateOut(created=created, skipped=skipped)


@router.post("/{payout_id}/status")
def change_payout_status(
    payout_id: int,
    data: PayoutStatusIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    payout = db.get(Payout, payout_id)
    if payout is None:
        raise HTTPException(status_code=404, detail="Виплату не знайдено")
    if NEXT_STATUS.get(payout.status) != data.status:
        raise HTTPException(status_code=400, detail="Недопустима зміна статусу виплати")
    payout.status = data.status
    db.commit()
    return {"ok": True}
