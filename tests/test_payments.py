"""Список платежів, фільтри, сортування, картка платежу і зміна статусу"""

from decimal import Decimal


def test_payments_page_size(operator):
    data = operator.get("/api/payments", params={"page_size": 10}).json()
    assert len(data["items"]) == 10
    assert data["total"] > 10


def test_filter_by_status(operator):
    data = operator.get("/api/payments", params={"status": "declined", "page_size": 50}).json()
    assert data["items"]
    assert all(p["status"] == "declined" for p in data["items"])


def test_status_counts_match_total(operator):
    data = operator.get("/api/payments", params={"page_size": 1}).json()
    assert sum(data["status_counts"].values()) == data["total"]


def test_sort_by_amount(operator):
    items = operator.get("/api/payments", params={"sort": "-amount", "page_size": 20}).json()["items"]
    amounts = [Decimal(p["amount"]) for p in items]
    assert amounts == sorted(amounts, reverse=True)


def test_filter_by_amount_and_date(operator):
    params = {"amount_min": 500, "amount_max": 1000, "date_from": "2026-10-01", "date_to": "2026-10-31"}
    items = operator.get("/api/payments", params={**params, "page_size": 50}).json()["items"]
    assert all(Decimal("500") <= Decimal(p["amount"]) <= Decimal("1000") for p in items)
    assert all(p["created_at"].startswith("2026-10") for p in items)


def test_search_by_order_ref(operator, paid_payment):
    payment_id = paid_payment()
    detail = operator.get(f"/api/payments/{payment_id}").json()
    found = operator.get("/api/payments", params={"search": detail["order_ref"]}).json()
    assert found["total"] == 1


def test_payment_detail_has_history(operator, paid_payment):
    detail = operator.get(f"/api/payments/{paid_payment()}").json()
    assert [h["new_status"] for h in detail["history"]] == ["created", "processing", "paid"]
    assert Decimal(detail["refundable_amount"]) == Decimal(detail["amount"])


def test_fee_calculated_by_tariff(db, operator, new_payment):
    payment_id = new_payment("1000.00")
    with db.cursor() as cur:
        cur.execute(
            """SELECT p.fee, t.percent_fee, t.fixed_fee, t.min_fee
               FROM payment p JOIN merchant m USING (merchant_id) JOIN tariff t USING (tariff_id)
               WHERE p.payment_id = %s""",
            (payment_id,),
        )
        fee, percent, fixed, minimum = cur.fetchone()
    expected = max((Decimal("1000") * percent / 100 + fixed).quantize(Decimal("0.01")), minimum)
    assert fee == expected


def test_operator_changes_status(operator, new_payment):
    payment_id = new_payment()
    response = operator.post(f"/api/payments/{payment_id}/status", json={"status": "processing", "comment": "Тест"})
    assert response.status_code == 200
    history = operator.get(f"/api/payments/{payment_id}").json()["history"]
    assert history[-1]["new_status"] == "processing"
    assert history[-1]["changed_by_login"] == "operator1"
    assert history[-1]["comment"] == "Тест"


def test_invalid_transition_rejected(operator, paid_payment):
    response = operator.post(f"/api/payments/{paid_payment()}/status", json={"status": "created"})
    assert response.status_code == 400
    assert "Недопустимий перехід статусу" in response.json()["detail"]
