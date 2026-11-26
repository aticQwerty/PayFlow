"""Повернення: список і обробка оператором"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_current_user, get_db, require_operator
from ..models import Refund, RefundReportView
from ..schemas import RefundListItem, RefundPage, RefundProcessIn, RefundStatus

router = APIRouter(prefix="/api/refunds", tags=["Повернення"])


@router.get("", response_model=RefundPage)
def list_refunds(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    status: RefundStatus | None = None,
    merchant_id: int | None = None,
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    conditions = []
    if user.role == "merchant":
        conditions.append(RefundReportView.merchant_id == user.merchant_id)
    elif merchant_id is not None:
        conditions.append(RefundReportView.merchant_id == merchant_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(RefundReportView.order_ref.ilike(pattern),
                              RefundReportView.customer_email.ilike(pattern)))

    status_counts = dict(db.execute(
        select(RefundReportView.status, func.count()).where(*conditions).group_by(RefundReportView.status)
    ).all())

    stmt = select(RefundReportView).where(*conditions)
    if status:
        stmt = stmt.where(RefundReportView.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.order_by(RefundReportView.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return RefundPage(
        items=[RefundListItem.model_validate(r) for r in rows],
        total=total, page=page, page_size=page_size,
        status_counts=status_counts,
    )


@router.post("/{refund_id}/process")
def process_refund(
    refund_id: int,
    data: RefundProcessIn,
    user: CurrentUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    if db.get(Refund, refund_id) is None:
        raise HTTPException(status_code=404, detail="Повернення не знайдено")
    # після підтвердження функція сама змінить статус платежу
    db.execute(select(func.process_refund(refund_id, data.approve, user.user_id)))
    db.commit()
    return {"ok": True}
