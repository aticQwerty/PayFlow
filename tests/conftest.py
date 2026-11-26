"""
Спільні фікстури для тестів.

Тести працюють з тестовою базою payflow, заповненою скриптом generate_data.py.
Бекенд підключається через ролі з backend/.env, а для підготовки даних
використовується підключення адміністратора (змінна PAYFLOW_DSN).
"""

import os
import sys
import uuid
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.main import app  # noqa: E402

ADMIN_DSN = os.getenv("PAYFLOW_DSN", "postgresql://postgres:qwerty@localhost:5432/payflow")
PASSWORD = "payflow123"


@pytest.fixture
def db():
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        yield conn


def login(username: str) -> TestClient:
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"login": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return client


@pytest.fixture
def operator():
    return login("operator1")


@pytest.fixture
def merchant():
    return login("shop05")


@pytest.fixture
def merchant_id(merchant):
    return merchant.get("/api/auth/me").json()["merchant_id"]


@pytest.fixture
def new_payment(db, merchant_id):
    """Створює новий платіж магазину shop05 у статусі created і повертає його id"""
    def create(amount="1000.00"):
        with db.cursor() as cur:
            cur.execute("SELECT customer_id, card_id FROM card ORDER BY card_id LIMIT 1")
            customer_id, card_id = cur.fetchone()
            cur.execute(
                """INSERT INTO payment (merchant_id, customer_id, card_id, order_ref, amount)
                   VALUES (%s, %s, %s, %s, %s) RETURNING payment_id""",
                (merchant_id, customer_id, card_id, f"TEST-{uuid.uuid4().hex[:8]}", amount),
            )
            return cur.fetchone()[0]
    return create


@pytest.fixture
def paid_payment(db, new_payment):
    """Новий платіж, доведений до статусу paid"""
    def create(amount="1000.00"):
        payment_id = new_payment(amount)
        with db.cursor() as cur:
            cur.execute("SELECT change_payment_status(%s, 'processing')", (payment_id,))
            cur.execute("SELECT change_payment_status(%s, 'paid')", (payment_id,))
        return payment_id
    return create
