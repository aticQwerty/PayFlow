"""Звіти, огляд і модуль імпорту CSV"""

from decimal import Decimal
from pathlib import Path

from conftest import ADMIN_DSN
from import_csv import import_file

SAMPLE = Path(__file__).resolve().parent.parent / "scripts" / "sample_import.csv"


def test_turnover_report_net_amount(operator):
    rows = operator.get("/api/reports/turnover", params={"date_from": "2026-10-01", "date_to": "2026-10-31"}).json()
    assert rows
    for r in rows:
        net = Decimal(r["turnover"]) - Decimal(r["fee_amount"]) - Decimal(r["refund_amount"])
        assert Decimal(r["net_amount"]) == net


def test_report_wrong_period(operator):
    response = operator.get("/api/reports/turnover", params={"date_from": "2026-10-31", "date_to": "2026-10-01"})
    assert response.status_code == 400


def test_dashboard_series_length(operator):
    data = operator.get("/api/dashboard", params={"days": 30}).json()
    assert len(data["series"]) == 30
    assert len(data["top_merchants"]) == 5


def test_import_validation_dry_run():
    report = import_file(str(SAMPLE), "shop05", dry_run=True, dsn=ADMIN_DSN)
    reasons = " ".join(reason for _, reason in report.errors)
    assert "неправильний email" in reasons
    assert "місяць дії картки" in reasons
    assert "сума має бути більшою за нуль" in reasons
