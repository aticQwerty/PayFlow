"""Розмежування доступу: на рівні API і на рівні ролей PostgreSQL"""

import psycopg
import pytest

from conftest import ADMIN_DSN


def test_merchant_sees_only_own_payments(merchant, merchant_id):
    items = merchant.get("/api/payments", params={"merchant_id": 1, "page_size": 100}).json()["items"]
    assert items
    assert all(p["merchant_id"] == merchant_id for p in items)


def test_merchant_cannot_open_foreign_payment(db, merchant, merchant_id):
    with db.cursor() as cur:
        cur.execute("SELECT payment_id FROM payment WHERE merchant_id <> %s LIMIT 1", (merchant_id,))
        foreign_id = cur.fetchone()[0]
    assert merchant.get(f"/api/payments/{foreign_id}").status_code == 404


def test_merchant_cannot_change_status(merchant, new_payment):
    response = merchant.post(f"/api/payments/{new_payment()}/status", json={"status": "processing"})
    assert response.status_code == 403


@pytest.mark.parametrize("url", ["/api/merchants", "/api/tariffs", "/api/merchants/short"])
def test_merchant_cannot_open_operator_pages(merchant, url):
    assert merchant.get(url).status_code == 403


def test_merchant_report_only_by_days(merchant):
    rows = merchant.get("/api/reports/turnover",
                        params={"date_from": "2026-10-01", "date_to": "2026-10-31", "group": "merchant"}).json()
    assert all(len(r["key"]) == 10 for r in rows)  # ключ звіту - дата, а не магазин


def merchant_role_connection():
    params = psycopg.conninfo.conninfo_to_dict(ADMIN_DSN)
    params.update(user="pf_merchant", password="merchant_pass")
    return psycopg.connect(**params)


def test_db_role_cannot_update_payment():
    with merchant_role_connection() as conn, conn.cursor() as cur:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("UPDATE payment SET status = 'paid' WHERE payment_id = 1")


def test_db_role_cannot_read_password_hash():
    with merchant_role_connection() as conn, conn.cursor() as cur:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("SELECT password_hash FROM app_user")


def test_payment_amount_cannot_be_changed(db, new_payment):
    payment_id = new_payment()
    with db.cursor() as cur, pytest.raises(psycopg.errors.RaiseException):
        cur.execute("UPDATE payment SET amount = 1 WHERE payment_id = %s", (payment_id,))
