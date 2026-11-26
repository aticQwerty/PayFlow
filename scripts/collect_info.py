import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import psycopg

DSN = os.getenv("PAYFLOW_DSN", "postgresql://postgres:qwerty@localhost:5432/payflow")


class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for s in self.streams:
            s.write(text)

    def flush(self):
        for s in self.streams:
            s.flush()


sys.stdout.reconfigure(encoding="utf-8", errors="replace")
_log = open(ROOT / "info.txt", "w", encoding="utf-8")
sys.stdout = Tee(sys.stdout, _log)


def section(title):
    print()
    print("=" * 10, title, "=" * 10)


def run(cmd):
    exe = shutil.which(cmd[0])
    if exe is None:
        return "не знайдено"
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, cwd=ROOT, timeout=60)
        if out.returncode != 0:
            return "помилка: " + out.stderr.strip()
        return out.stdout.strip()
    except Exception as e:
        return f"помилка: {e}"


section("Система")
print("ОС:", platform.platform(), platform.win32_edition() if hasattr(platform, "win32_edition") else "")
print("Процесор:", platform.processor())
print("Python:", sys.version.split()[0])
for pkg in ["fastapi", "starlette", "uvicorn", "SQLAlchemy", "psycopg", "pwdlib", "pytest", "Faker", "httpx"]:
    try:
        print(f"{pkg}: {metadata.version(pkg)}")
    except metadata.PackageNotFoundError:
        print(f"{pkg}: не встановлено")
print("psql:", run(["psql", "--version"]))
print("node:", run(["node", "-v"]))
print("npm:", run(["npm.cmd" if os.name == "nt" else "npm", "-v"]))
print("git:", run(["git", "--version"]))

section("Git")
files = [f for f in run(["git", "ls-files"]).splitlines() if not f.startswith("помилка")]
print("файлів у репозиторії:", len(files))
print("з node_modules:", sum("node_modules/" in f for f in files))
print(".env у репозиторії:", [f for f in files if f.endswith(".env")])
print("гілка:", run(["git", "branch", "--show-current"]))
print("remote:", run(["git", "remote", "-v"]) or "немає")
status = [f for f in run(["git", "status", "--short"]).splitlines() if not f.startswith("помилка")]
print("незакомічених змін:", len(status))
print("\n".join(status[:15]))
print("останні коміти:")
print(run(["git", "log", "--oneline", "-5"]) or "немає")

section("База даних")
with psycopg.connect(DSN) as conn:
    q = lambda sql: conn.execute(sql).fetchall()
    print(q("select version()")[0][0])
    for t in ["tariff", "app_user", "operator", "merchant", "customer", "card", "payment",
              "payment_status_history", "refund", "payout", "payout_item"]:
        print(f"{t}: {q(f'select count(*) from {t}')[0][0]}")
    print("платежі за статусами:", q("select status, count(*) from payment group by 1 order by 2 desc"))
    print("період платежів:", q("select min(created_at)::date, max(created_at)::date from payment")[0])
    print("тестових (TEST-/IMP-):", q("select count(*) from payment where order_ref like 'TEST-%' or order_ref like 'IMP-%'")[0][0])
    print("повернення за статусами:", q("select status, count(*) from refund group by 1"))
    print("розмір бази:", q("select pg_size_pretty(pg_database_size(current_database()))")[0][0])

section("Швидкодія API")
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
r = client.post("/api/auth/login", json={"login": "operator1", "password": "payflow123"})
print("вхід:", r.status_code)
checks = {
    "звіт по магазинах, жовтень": "/api/reports/turnover?date_from=2026-10-01&date_to=2026-10-31&group=merchant",
    "звіт по днях, жовтень": "/api/reports/turnover?date_from=2026-10-01&date_to=2026-10-31&group=day",
    "причини повернень, жовтень": "/api/reports/refund-reasons?date_from=2026-10-01&date_to=2026-10-31",
    "список платежів з лічильниками": "/api/payments?page_size=25",
    "огляд за 30 днів": "/api/dashboard?days=30",
    "огляд за 90 днів": "/api/dashboard?days=90",
}
for name, url in checks.items():
    client.get(url)
    times = []
    for _ in range(10):
        t = time.perf_counter()
        resp = client.get(url)
        times.append((time.perf_counter() - t) * 1000)
    print(f"{name}: код {resp.status_code}, мін {min(times):.0f} мс, медіана {statistics.median(times):.0f} мс, макс {max(times):.0f} мс")

print()
print("Готово, все записано у файл", ROOT / "info.txt")
