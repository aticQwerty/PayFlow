"""Повернення коштів і виплати магазинам"""

from datetime import date
from decimal import Decimal

import psycopg
import pytest


def test_refund_more_than_amount_rejected(merchant, paid_payment):
    response = merchant.post(f"/api/payments/{paid_payment('500.00')}/refunds",
                             json={"amount": "600.00", "reason": "Тестове повернення"})
    assert response.status_code == 400
    assert "перевищує суму платежу" in response.json()["detail"]


def test_refund_for_unpaid_payment_rejected(merchant, new_payment):
    response = merchant.post(f"/api/payments/{new_payment()}/refunds",
                             json={"amount": "10.00", "reason": "Тестове повернення"})
    assert response.status_code == 400


def test_partial_then_full_refund(merchant, operator, paid_payment):
    payment_id = paid_payment("1000.00")

    first = merchant.post(f"/api/payments/{payment_id}/refunds", json={"amount": "400.00", "reason": "Частина товару"})
    operator.post(f"/api/refunds/{first.json()['refund_id']}/process", json={"approve": True})
    assert operator.get(f"/api/payments/{payment_id}").json()["status"] == "partially_refunded"

    second = merchant.post(f"/api/payments/{payment_id}/refunds", json={"amount": "600.00", "reason": "Решта товару"})
    operator.post(f"/api/refunds/{second.json()['refund_id']}/process", json={"approve": True})
    detail = operator.get(f"/api/payments/{payment_id}").json()
    assert detail["status"] == "refunded"
    assert Decimal(detail["refunded_amount"]) == Decimal("1000.00")


def test_refund_processed_only_once(merchant, operator, paid_payment):
    refund = merchant.post(f"/api/payments/{paid_payment()}/refunds", json={"amount": "10.00", "reason": "Тест"})
    refund_id = refund.json()["refund_id"]
    assert operator.post(f"/api/refunds/{refund_id}/process", json={"approve": False}).status_code == 200
    second = operator.post(f"/api/refunds/{refund_id}/process", json={"approve": True})
    assert second.status_code == 400


def test_payout_for_current_month_rejected(operator):
    today = date.today().replace(day=1).isoformat()
    response = operator.post("/api/payouts/generate", json={"month": today, "merchant_id": 1})
    assert response.status_code == 400


def test_payout_amounts_are_consistent(operator):
    for p in operator.get("/api/payouts", params={"page_size": 50}).json()["items"]:
        gross, fee, refund, net = (Decimal(p[k]) for k in ("gross_amount", "fee_amount", "refund_amount", "net_amount"))
        assert net == gross - fee - refund


def test_payment_cannot_be_paid_out_twice(db):
    with db.cursor() as cur:
        cur.execute("SELECT payout_id, payment_id FROM payout_item LIMIT 1")
        payout_id, payment_id = cur.fetchone()
        cur.execute("SELECT payout_id FROM payout WHERE payout_id <> %s LIMIT 1", (payout_id,))
        other = cur.fetchone()[0]
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute("INSERT INTO payout_item (payout_id, payment_id) VALUES (%s, %s)", (other, payment_id))
