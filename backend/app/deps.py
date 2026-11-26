"""Спільні залежності FastAPI: поточний користувач, перевірка ролі, сесія бази"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from .database import session_factories


@dataclass
class CurrentUser:
    user_id: int
    login: str
    role: str
    display_name: str
    merchant_id: int | None = None
    operator_id: int | None = None


def get_current_user(request: Request) -> CurrentUser:
    data = request.session.get("user")
    if not data:
        raise HTTPException(status_code=401, detail="Потрібно увійти в систему")
    return CurrentUser(**data)


def require_operator(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "operator":
        raise HTTPException(status_code=403, detail="Доступно тільки оператору PayFlow")
    return user


def require_merchant(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "merchant":
        raise HTTPException(status_code=403, detail="Доступно тільки магазину")
    return user


def get_db(user: CurrentUser = Depends(get_current_user)):
    """Сесія бази під роллю PostgreSQL поточного користувача"""
    with session_factories[user.role]() as session:
        yield session


def get_auth_db():
    """Сесія під роллю pf_auth, тільки для входу"""
    with session_factories["auth"]() as session:
        yield session
