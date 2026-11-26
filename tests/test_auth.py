"""Вхід у систему, сесія і захист від запитів з чужих сайтів"""

from fastapi.testclient import TestClient

from conftest import PASSWORD, app


def test_login_wrong_password():
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"login": "operator1", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Невірний логін або пароль"


def test_login_unknown_user():
    client = TestClient(app)
    response = client.post("/api/auth/login", json={"login": "nobody", "password": PASSWORD})
    assert response.status_code == 401


def test_login_operator(operator):
    me = operator.get("/api/auth/me").json()
    assert me["role"] == "operator"
    assert me["operator_id"] is not None


def test_login_merchant(merchant):
    me = merchant.get("/api/auth/me").json()
    assert me["role"] == "merchant"
    assert me["merchant_id"] is not None


def test_logout(operator):
    assert operator.post("/api/auth/logout").status_code == 200
    assert operator.get("/api/auth/me").status_code == 401


def test_without_login():
    client = TestClient(app)
    assert client.get("/api/payments").status_code == 401


def test_request_from_foreign_site_blocked():
    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        json={"login": "operator1", "password": PASSWORD},
        headers={"Origin": "https://evil.example.com"},
    )
    assert response.status_code == 403
