"""
PayFlow API

Запуск з папки backend:
    py -m uvicorn app.main:app --reload
Документація API: http://127.0.0.1:8000/docs
"""

import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.middleware.sessions import SessionMiddleware

from . import config
from .routers import auth, dashboard, merchants, payments, payouts, refunds, reports, tariffs

logger = logging.getLogger("payflow")

app = FastAPI(title="PayFlow API", version="1.0")

app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    session_cookie="payflow_session",
    max_age=config.SESSION_MAX_AGE,
    same_site="lax",
    https_only=False,
)


@app.middleware("http")
async def check_origin(request: Request, call_next):
    """
    Захист від CSRF: браузер завжди додає заголовок Origin до POST-запитів.
    Якщо запит прийшов з чужого сайту, відхиляємо його.
    Дозволені: сам бекенд (сторінка /docs) і фронтенд з ALLOWED_ORIGINS.
    """
    origin = request.headers.get("origin")
    if (origin
            and request.method not in ("GET", "HEAD", "OPTIONS")
            and request.url.path.startswith("/api/")):
        own_origin = f"{request.url.scheme}://{request.headers.get('host')}"
        if origin != own_origin and origin not in config.ALLOWED_ORIGINS:
            return JSONResponse(status_code=403, content={"detail": "Запит з чужого сайту відхилено"})
    return await call_next(request)


@app.exception_handler(DBAPIError)
async def database_error_handler(request: Request, exc: DBAPIError):
    """Помилки з функцій і тригерів бази (RAISE EXCEPTION) повертаємо користувачу як 400"""
    original = exc.orig
    if isinstance(original, psycopg.errors.RaiseException):
        return JSONResponse(status_code=400, content={"detail": original.diag.message_primary})
    if isinstance(original, psycopg.errors.InsufficientPrivilege):
        return JSONResponse(status_code=403, content={"detail": "Недостатньо прав"})
    if isinstance(original, (psycopg.errors.CheckViolation, psycopg.errors.UniqueViolation,
                             psycopg.errors.ForeignKeyViolation)):
        return JSONResponse(status_code=400, content={"detail": original.diag.message_primary})
    logger.exception("Помилка бази даних", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Помилка бази даних"})


for module in (auth, dashboard, payments, refunds, payouts, merchants, tariffs, reports):
    app.include_router(module.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
