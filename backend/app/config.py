"""Налаштування з файлу backend/.env"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _get(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None:
        raise RuntimeError(f"Не задано змінну {name} у файлі backend/.env")
    return value


DB_HOST = _get("DB_HOST", "localhost")
DB_PORT = int(_get("DB_PORT", "5432"))
DB_NAME = _get("DB_NAME", "payflow")

DB_USERS = {
    "auth": (_get("DB_AUTH_USER"), _get("DB_AUTH_PASSWORD")),
    "operator": (_get("DB_OPERATOR_USER"), _get("DB_OPERATOR_PASSWORD")),
    "merchant": (_get("DB_MERCHANT_USER"), _get("DB_MERCHANT_PASSWORD")),
}

SECRET_KEY = _get("SECRET_KEY")

# Адреси фронтенду, з яких дозволені запити, що змінюють дані
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in _get("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
SESSION_MAX_AGE = 8 * 60 * 60  # 8 годин
