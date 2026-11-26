"""Звіти за період: оборот по магазинах або по днях, причини повернень"""

from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_current_user, get_db
from ..models import DailyPaymentsView, RefundReportView
from ..schemas import RefundReasonRow, TurnoverRow

router = APIRouter(prefix="/api/reports", tags=["Звіти"])


def _check_period(date_from: date, date_to: date):
    if date_to < date_from:
        raise HTTPException(status_code=400, detail="Кінець періоду раніше за початок")
    if (date_to - date_from).days > 366:
        raise HTTPException(status_code=400, detail="Період не може бути більшим за рік")


@router.get("/turnover", response_model=list[TurnoverRow])
def turnover_report(
    date_from: date,
    date_to: date,
    group: Literal["merchant", "day"] = "merchant",
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _check_period(date_from, date_to)
    if user.role == "merchant": group = "day"  

    v = DailyPaymentsView
    scope = [v.merchant_id == user.merchant_id] if user.role == "merchant" else []
    keys = [v.merchant_id, v.merchant_name] if group == "merchant" else [v.day]

    rows = db.execute(
        select(*keys,
               func.sum(v.total_count), func.sum(v.success_count), func.sum(v.declined_count),
               func.sum(v.turnover), func.sum(v.fee_amount))
        .where(v.day.between(date_from, date_to), *scope)
        .group_by(*keys)
        .order_by(func.sum(v.turnover).desc() if group == "merchant" else v.day)
    ).all()

    # повернення, виконані в цьому періоді
    r = RefundReportView
    refund_key = r.merchant_id if group == "merchant" else func.date(r.processed_at)
    refund_scope = [r.merchant_id == user.merchant_id] if user.role == "merchant" else []
    refunds = dict(db.execute(
        select(refund_key, func.sum(r.amount))
        .where(r.status == "completed",
               r.processed_at >= date_from,
               r.processed_at < date_to + timedelta(days=1),
               *refund_scope)
        .group_by(refund_key)
    ).all())

    result = []
    for row in rows:
        if group == "merchant":
            key, label, *values = row
        else:
            key, *values = row
            label = key.strftime("%d.%m.%Y")
        total, success, declined, turnover, fee = values
        refund = refunds.get(key, 0)
        result.append(TurnoverRow(
            key=str(key), label=label, total_count=total, success_count=success,
            declined_count=declined, turnover=turnover, fee_amount=fee,
            refund_amount=refund, net_amount=turnover - fee - refund,
        ))
    return result


@router.get("/refund-reasons", response_model=list[RefundReasonRow])
def refund_reasons_report(
    date_from: date,
    date_to: date,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _check_period(date_from, date_to)
    r = RefundReportView
    scope = [r.merchant_id == user.merchant_id] if user.role == "merchant" else []
    rows = db.execute(
        select(r.reason, func.count(), func.sum(r.amount))
        .where(r.status == "completed",
               r.processed_at >= date_from,
               r.processed_at < date_to + timedelta(days=1),
               *scope)
        .group_by(r.reason)
        .order_by(func.sum(r.amount).desc())
    ).all()
    return [RefundReasonRow(reason=reason, refund_count=count, refund_amount=amount)
            for reason, count, amount in rows]
