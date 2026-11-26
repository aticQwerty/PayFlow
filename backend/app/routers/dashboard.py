"""Огляд: ключові показники за період, графік по днях, топ магазинів"""

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_current_user, get_db
from ..models import DailyPaymentsView, PaymentListView, RefundReportView
from ..schemas import DailyPoint, DashboardOut, Kpi, PaymentListItem, TopMerchant

router = APIRouter(prefix="/api/dashboard", tags=["Огляд"])


def _scope(user: CurrentUser, column):
    return [column == user.merchant_id] if user.role == "merchant" else []


def _kpi(db: Session, user: CurrentUser, start: date, end: date) -> Kpi:
    v = DailyPaymentsView
    row = db.execute(
        select(
            func.coalesce(func.sum(v.turnover), 0),
            func.coalesce(func.sum(v.success_count), 0),
            func.coalesce(func.sum(v.total_count), 0),
            func.coalesce(func.sum(v.declined_count), 0),
            func.coalesce(func.sum(v.fee_amount), 0),
        ).where(v.day.between(start, end), *_scope(user, v.merchant_id))
    ).one()

    r = RefundReportView
    refunds = db.scalar(
        select(func.coalesce(func.sum(r.amount), 0)).where(
            r.status == "completed",
            r.processed_at >= start,
            r.processed_at < end + timedelta(days=1),
            *_scope(user, r.merchant_id),
        )
    )
    return Kpi(turnover=row[0], success_count=row[1], total_count=row[2],
               declined_count=row[3], fee_amount=row[4], refund_amount=refunds)


@router.get("", response_model=DashboardOut)
def dashboard(
    days: int = Query(default=30, ge=1, le=365),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    end = date.today()
    start = end - timedelta(days=days - 1)
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)

    v = DailyPaymentsView
    daily = {
        day: (turnover, success, declined)
        for day, turnover, success, declined in db.execute(
            select(v.day, func.sum(v.turnover), func.sum(v.success_count), func.sum(v.declined_count))
            .where(v.day.between(start, end), *_scope(user, v.merchant_id))
            .group_by(v.day)
        ).all()
    }
    # дні без платежів теж показуємо на графіку, з нулями
    series = []
    for i in range(days):
        day = start + timedelta(days=i)
        turnover, success, declined = daily.get(day, (Decimal("0"), 0, 0))
        series.append(DailyPoint(day=day, turnover=turnover, success_count=success, declined_count=declined))

    top = []
    if user.role == "operator":
        top = [
            TopMerchant(merchant_id=mid, merchant_name=name, turnover=turnover, success_count=success)
            for mid, name, turnover, success in db.execute(
                select(v.merchant_id, v.merchant_name, func.sum(v.turnover), func.sum(v.success_count))
                .where(v.day.between(start, end))
                .group_by(v.merchant_id, v.merchant_name)
                .order_by(func.sum(v.turnover).desc())
                .limit(5)
            ).all()
        ]

    r = RefundReportView
    pending_refunds = db.scalar(
        select(func.count()).select_from(r).where(r.status == "requested", *_scope(user, r.merchant_id))
    )

    p = PaymentListView
    recent = db.scalars(
        select(p).where(*_scope(user, p.merchant_id)).order_by(p.created_at.desc()).limit(6)
    ).all()

    return DashboardOut(
        date_from=start, date_to=end,
        current=_kpi(db, user, start, end),
        previous=_kpi(db, user, prev_start, prev_end),
        series=series,
        top_merchants=top,
        pending_refunds=pending_refunds,
        recent_payments=[PaymentListItem.model_validate(x) for x in recent],
    )
