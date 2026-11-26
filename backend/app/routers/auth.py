"""Вхід, вихід і поточний користувач"""

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import CurrentUser, get_auth_db, get_current_user
from ..models import AppUser, Merchant, Operator
from ..schemas import LoginIn, UserOut
from ..security import verify_password

router = APIRouter(prefix="/api/auth", tags=["Авторизація"])

WRONG_CREDENTIALS = "Невірний логін або пароль"


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_auth_db)):
    user = db.scalar(select(AppUser).where(AppUser.login == data.login))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail=WRONG_CREDENTIALS)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Обліковий запис заблоковано")

    current = CurrentUser(user_id=user.user_id, login=user.login, role=user.role, display_name=user.login)

    if user.role == "operator":
        operator = db.scalar(select(Operator).where(Operator.user_id == user.user_id))
        current.operator_id = operator.operator_id
        current.display_name = operator.full_name
    else:
        merchant = db.scalar(select(Merchant).where(Merchant.user_id == user.user_id))
        if not merchant.is_active:
            raise HTTPException(status_code=403, detail="Магазин відключено від PayFlow")
        current.merchant_id = merchant.merchant_id
        current.display_name = merchant.name

    request.session.clear()
    request.session["user"] = asdict(current)
    return asdict(current)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user)):
    return asdict(user)
