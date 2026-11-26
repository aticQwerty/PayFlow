"""Платежі: список з фільтрами, картка платежу, зміна статусу, запит на повернення"""

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_current_user, get_db, require_operator
from ..models import AppUser, Payment, PaymentListView, PaymentStatusHistory, Refund
from ..schemas import (HistoryItem, PaymentDetail, PaymentListItem, PaymentPage, PaymentStatus,
                       RefundCreateIn, RefundItem, StatusChangeIn)

router = APIRouter(prefix="/api/payments", tags=["Платежі"])

SORT_COLUMNS = {
    "created_at": PaymentListView.created_at,
    "amount": PaymentListView.amount,
}


def get_own_payment(db: Session, user: CurrentUser, payment_id: int) -> Payment:
    """Платіж з перевіркою доступу: магазин бачить тільки свої"""
    payment = db.get(Payment, payment_id)
    if payment is None or (user.role == "merchant" and payment.merchant_id != user.merchant_id):
        raise HTTPException(status_code=404, detail="Платіж не знайдено")
    return payment


@router.get("", response_model=PaymentPage)
def list_payments(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    date_from: date | None = None,
    date_to: date | None = None,
    merchant_id: int | None = None,
    status: list[PaymentStatus] | None = Query(default=None),
    amount_min: Decimal | None = None,
    amount_max: Decimal | None = None,
    search: str | None = Query(default=None, max_length=100),
    sort: Literal["created_at", "-created_at", "amount", "-amount"] = "-created_at",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    # умови без статусу: від них рахуємо кількість для вкладок зі статусами
    conditions = []
    if user.role == "merchant":
        conditions.append(PaymentListView.merchant_id == user.merchant_id)
    elif merchant_id is not None:
        conditions.append(PaymentListView.merchant_id == merchant_id)
    if date_from:
        conditions.append(PaymentListView.created_at >= date_from)
    if date_to:
        conditions.append(PaymentListView.created_at < date_to + timedelta(days=1))
    if amount_min is not None:
        conditions.append(PaymentListView.amount >= amount_min)
    if amount_max is not None:
        conditions.append(PaymentListView.amount <= amount_max)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(PaymentListView.order_ref.ilike(pattern),
                              PaymentListView.customer_email.ilike(pattern)))

    status_counts = dict(db.execute(
        select(PaymentListView.status, func.count())
        .where(*conditions)
        .group_by(PaymentListView.status)
    ).all())

    stmt = select(PaymentListView).where(*conditions)
    if status:
        stmt = stmt.where(PaymentListView.status.in_(status))

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))

    column = SORT_COLUMNS[sort.lstrip("-")]
    order = column.desc() if sort.startswith("-") else column.asc()
    rows = db.scalars(
        stmt.order_by(order, PaymentListView.payment_id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaymentPage(
        items=[PaymentListItem.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        status_counts=status_counts,
    )


@router.get("/{payment_id}", response_model=PaymentDetail)
def get_payment(
    payment_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_own_payment(db, user, payment_id)
    payment = db.get(PaymentListView, payment_id)

    history_rows = db.execute(
        select(PaymentStatusHistory, AppUser.login)
        .outerjoin(AppUser, AppUser.user_id == PaymentStatusHistory.changed_by)
        .where(PaymentStatusHistory.payment_id == payment_id)
        .order_by(PaymentStatusHistory.changed_at, PaymentStatusHistory.history_id)
    ).all()

    refunds = db.scalars(
        select(Refund).where(Refund.payment_id == payment_id).order_by(Refund.created_at)
    ).all()

    refunded = sum((r.amount for r in refunds if r.status == "completed"), Decimal("0"))
    reserved = sum((r.amount for r in refunds if r.status != "rejected"), Decimal("0"))
    refundable = payment.amount - reserved if payment.status in ("paid", "partially_refunded") else Decimal("0")

    return PaymentDetail(
        **PaymentListItem.model_validate(payment).model_dump(),
        description=payment.description,
        refunded_amount=refunded,
        refundable_amount=max(refundable, Decimal("0")),
        history=[
            HistoryItem(old_status=h.old_status, new_status=h.new_status, changed_at=h.changed_at,
                        changed_by_login=login, comment=h.comment)
            for h, login in history_rows
        ],
        refunds=[RefundItem.model_validate(r) for r in refunds],
    )


@router.post("/{payment_id}/status")
def change_status(
    payment_id: int,
    data: StatusChangeIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    # чи дозволений перехід, перевіряє сама база (тригер trg_payment_before)
    db.execute(select(func.change_payment_status(payment_id, data.status, user.user_id, data.comment)))
    db.commit()
    return {"ok": True}


@router.post("/{payment_id}/refunds")
def create_refund(
    payment_id: int,
    data: RefundCreateIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_own_payment(db, user, payment_id)
    # перевірки суми і статусу платежу виконує функція create_refund() у базі
    refund_id = db.scalar(select(func.create_refund(payment_id, data.amount, data.reason, user.user_id)))
    db.commit()
    return {"refund_id": refund_id}
