"""
Імпорт платежів магазину з CSV-файлу в базу PayFlow.

Кожен рядок файлу перевіряється окремо. Рядки з помилками пропускаються,
а в кінці виводиться звіт: скільки прийнято, скільки відхилено і чому.
Нові покупці і картки створюються автоматично, наявні знаходяться за email і маскою.

Запуск:
  python import_csv.py payments.csv --merchant shop05
  python import_csv.py payments.csv --merchant shop05 --dry-run   (тільки перевірка, без запису)

Формат файлу (роздільник ; або ,  кодування UTF-8):
  order_ref;email;full_name;phone;card_mask;payment_system;exp_month;exp_year;amount;status;description
"""

import argparse
import csv
import os
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

import psycopg

sys.stdout.reconfigure(encoding="utf-8")

DSN = os.getenv("PAYFLOW_DSN", "postgresql://postgres:qwerty@localhost:5432/payflow")

REQUIRED = ["order_ref", "email", "card_mask", "payment_system", "exp_month", "exp_year", "amount"]
STATUSES = {"created": [], "processing": ["processing"], "paid": ["processing", "paid"],
            "declined": ["processing", "declined"]}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MASK_RE = re.compile(r"^[0-9]{4} [0-9]{2}\*\* \*\*\*\* [0-9]{4}$")


@dataclass
class Report:
    accepted: int = 0
    errors: list = field(default_factory=list)

    def reject(self, line: int, reason: str):
        self.errors.append((line, reason))


def read_rows(path: str):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(2048)
        f.seek(0)
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
        reader = csv.DictReader(f, delimiter=delimiter)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"У файлі немає обов'язкових колонок: {', '.join(missing)}")
        for line, row in enumerate(reader, start=2):
            yield line, {k: (v or "").strip() for k, v in row.items()}


def validate(row: dict) -> list[str]:
    problems = [f"не заповнено {name}" for name in REQUIRED if not row.get(name)]
    if problems:
        return problems

    try:
        amount = Decimal(row["amount"].replace(",", "."))
        if amount <= 0:
            problems.append("сума має бути більшою за нуль")
        elif amount.as_tuple().exponent < -2:
            problems.append("у сумі більше двох знаків після коми")
    except InvalidOperation:
        problems.append(f"сума '{row['amount']}' не є числом")

    if not EMAIL_RE.match(row["email"]):
        problems.append(f"неправильний email '{row['email']}'")
    if not MASK_RE.match(row["card_mask"]):
        problems.append("маска картки має бути у форматі 4441 11** **** 1234")
    if row["payment_system"] not in ("Visa", "Mastercard"):
        problems.append("платіжна система може бути тільки Visa або Mastercard")
    if not row["exp_month"].isdigit() or not 1 <= int(row["exp_month"]) <= 12:
        problems.append("місяць дії картки має бути від 1 до 12")
    if not row["exp_year"].isdigit() or not 2020 <= int(row["exp_year"]) <= 2100:
        problems.append("неправильний рік дії картки")
    status = row.get("status") or "created"
    if status not in STATUSES:
        problems.append(f"статус '{status}' не підтримується, можливі: {', '.join(STATUSES)}")
    return problems


def get_customer(cur, row) -> int:
    cur.execute("SELECT customer_id FROM customer WHERE email = %s", (row["email"],))
    found = cur.fetchone()
    if found:
        return found[0]
    cur.execute(
        "INSERT INTO customer (full_name, email, phone) VALUES (%s, %s, %s) RETURNING customer_id",
        (row.get("full_name") or None, row["email"], row.get("phone") or None),
    )
    return cur.fetchone()[0]


def get_card(cur, customer_id: int, row) -> int:
    cur.execute("SELECT card_id FROM card WHERE customer_id = %s AND card_mask = %s",
                (customer_id, row["card_mask"]))
    found = cur.fetchone()
    if found:
        return found[0]
    cur.execute(
        """INSERT INTO card (customer_id, card_mask, payment_system, exp_month, exp_year)
           VALUES (%s, %s, %s, %s, %s) RETURNING card_id""",
        (customer_id, row["card_mask"], row["payment_system"], int(row["exp_month"]), int(row["exp_year"])),
    )
    return cur.fetchone()[0]


def import_file(path: str, merchant_login: str, dry_run: bool = False, dsn: str = DSN) -> Report:
    report = Report()
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT m.merchant_id, m.is_active FROM merchant m
               JOIN app_user u ON u.user_id = m.user_id WHERE u.login = %s""",
            (merchant_login,),
        )
        merchant = cur.fetchone()
        if merchant is None:
            raise SystemExit(f"Магазин з логіном '{merchant_login}' не знайдено")
        merchant_id, is_active = merchant
        if not is_active:
            raise SystemExit("Магазин відключено, імпорт заборонено")

        for line, row in read_rows(path):
            problems = validate(row)
            if problems:
                report.reject(line, "; ".join(problems))
                continue

            # кожен рядок у своїй точці збереження: помилка не скасовує вже імпортовані рядки
            cur.execute("SAVEPOINT row_sp")
            try:
                customer_id = get_customer(cur, row)
                card_id = get_card(cur, customer_id, row)
                cur.execute(
                    """INSERT INTO payment (merchant_id, customer_id, card_id, order_ref, amount, description)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING payment_id""",
                    (merchant_id, customer_id, card_id, row["order_ref"],
                     Decimal(row["amount"].replace(",", ".")),
                     row.get("description") or f"Оплата замовлення {row['order_ref']}"),
                )
                payment_id = cur.fetchone()[0]
                for status in STATUSES[row.get("status") or "created"]:
                    cur.execute("SELECT change_payment_status(%s, %s, NULL, %s)",
                                (payment_id, status, "Імпорт з файлу"))
                cur.execute("RELEASE SAVEPOINT row_sp")
                report.accepted += 1
            except psycopg.errors.UniqueViolation:
                cur.execute("ROLLBACK TO SAVEPOINT row_sp")
                report.reject(line, f"замовлення {row['order_ref']} вже є в базі")
            except psycopg.Error as exc:
                cur.execute("ROLLBACK TO SAVEPOINT row_sp")
                report.reject(line, exc.diag.message_primary or str(exc))

        if dry_run:
            conn.rollback()
        else:
            conn.commit()
    return report


def main():
    parser = argparse.ArgumentParser(description="Імпорт платежів магазину з CSV")
    parser.add_argument("file", help="шлях до CSV-файлу")
    parser.add_argument("--merchant", required=True, help="логін магазину, наприклад shop05")
    parser.add_argument("--dry-run", action="store_true", help="тільки перевірити файл, нічого не записувати")
    args = parser.parse_args()

    report = import_file(args.file, args.merchant, args.dry_run)

    print(f"Прийнято рядків: {report.accepted}")
    print(f"Відхилено рядків: {len(report.errors)}")
    for line, reason in report.errors:
        print(f"  рядок {line}: {reason}")
    if args.dry_run:
        print("Режим перевірки: зміни в базу не записані")
    sys.exit(1 if report.errors and not report.accepted else 0)


if __name__ == "__main__":
    main()