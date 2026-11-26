"""
Генератор тестових даних для бази PayFlow.

Що робить:
  - очищає всі таблиці;
  - створює тарифи, операторів, магазини, покупців і картки;
  - генерує платежі за останні DAYS днів з історією статусів;
  - генерує повернення;
  - формує щомісячні виплати магазинам через функцію create_payout().

Запуск:
  pip install faker "psycopg[binary]" "pwdlib[argon2]"
  python generate_data.py

Пароль усіх тестових користувачів: DEMO_PASSWORD.
"""

import os
import random
import sys
from datetime import datetime, timedelta, date
from decimal import Decimal, ROUND_HALF_UP

import psycopg
from faker import Faker
from pwdlib import PasswordHash

# у Windows при перенаправленні виводу кодування консолі cp1252 і українські рядки падають
sys.stdout.reconfigure(encoding="utf-8")

DSN = os.getenv("PAYFLOW_DSN", "postgresql://postgres:qwerty@localhost:5432/payflow")

MERCHANTS = 40
CUSTOMERS = 3000
PAYMENTS = 40000
DAYS = 180
OPERATORS = 3
DEMO_PASSWORD = "payflow123"

fake = Faker("uk_UA")
Faker.seed(42)
random.seed(42)

NOW = datetime.now().astimezone()
CENT = Decimal("0.01")

TARIFFS = [
    # назва, відсоток, фіксована, мінімум, ймовірність для магазину
    ("Старт",   Decimal("2.75"), Decimal("0.00"), Decimal("3.00"), 0.45),
    ("Бізнес",  Decimal("2.20"), Decimal("0.00"), Decimal("2.00"), 0.40),
    ("Преміум", Decimal("1.80"), Decimal("1.50"), Decimal("0.00"), 0.15),
]

SHOP_NAMES = [
    "ТехноДім", "КнигаПлюс", "ЗооСвіт", "СпортЛайн", "Дитячий Світ Онлайн",
    "ГаджетХаб", "КавоМанія", "ЕкоФерма", "МодаСіті", "Дім і Сад",
    "АвтоДеталь", "БудМайстер", "ФотоПро", "МузТочка", "Краса і Догляд",
    "Хвостик", "ВелоДрайв", "Канцелярія 24", "ТурСпорядження", "ЧайЛавка",
    "СмартХоум", "Іграшкова Країна", "Взуттєва Полиця", "ЛампаЛюкс", "Посуд Маркет",
    "Рибальський Світ", "ГеймЗона", "Текстиль Хаус", "Солодка Крамниця", "Сад Город",
    "Ноут Сервіс", "Квіткова Лавка", "ВітаміниUA", "Мебля Онлайн", "Комп Маркет",
    "Подарунки Тут", "Аква Світ", "Спорт Харчування", "Ювелір Стиль", "Принт Студія",
]

TRANSLIT = dict(zip(
    "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя",
    ["a", "b", "v", "h", "g", "d", "e", "ie", "zh", "z", "y", "i", "i", "i", "k", "l", "m",
     "n", "o", "p", "r", "s", "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "iu", "ia"],
))

BINS = [("4149 49", "Visa"), ("4441 11", "Visa"), ("4731 21", "Visa"),
        ("5168 75", "Mastercard"), ("5375 41", "Mastercard"), ("5457 08", "Mastercard")]

DECLINE_REASONS = ["Недостатньо коштів", "Відмова банку-емітента",
                   "Перевищено ліміт", "Не пройдено 3-D Secure"]

REFUND_REASONS = ["Товар повернуто покупцем", "Скасування замовлення",
                  "Товару немає в наявності", "Пошкоджено при доставці",
                  "Помилкова оплата"]


def slug(name: str) -> str:
    text = "".join(TRANSLIT.get(ch, ch) for ch in name.lower())
    return "".join(ch for ch in text if ch.isalnum())


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def calc_fee(amount: Decimal, tariff) -> Decimal:
    _, percent, fixed, minimum, _ = tariff
    return max(money(amount * percent / 100 + fixed), minimum)


def random_time_in_day(day_start: datetime) -> datetime:
    # вдень і ввечері платежів більше, ніж уночі
    hour = random.choices(range(24), weights=[1, 1, 1, 1, 1, 2, 3, 5, 7, 8, 9, 9,
                                              10, 10, 9, 9, 9, 10, 11, 12, 12, 10, 6, 3])[0]
    return day_start + timedelta(hours=hour, minutes=random.randint(0, 59), seconds=random.randint(0, 59))


def main():
    password_hash = PasswordHash.recommended().hash(DEMO_PASSWORD)

    with psycopg.connect(DSN) as conn, conn.cursor() as cur:
        print("Очищення таблиць...")
        cur.execute("""
            TRUNCATE payout_item, payout, refund, payment_status_history, payment,
                     card, customer, merchant, operator, app_user, tariff
            RESTART IDENTITY CASCADE
        """)

        # Тарифи
        for name, percent, fixed, minimum, _ in TARIFFS:
            cur.execute("INSERT INTO tariff (name, percent_fee, fixed_fee, min_fee) VALUES (%s, %s, %s, %s)",
                        (name, percent, fixed, minimum))

        # Оператори PayFlow
        operator_users = []
        for i in range(1, OPERATORS + 1):
            cur.execute("INSERT INTO app_user (login, password_hash, role) VALUES (%s, %s, 'operator') RETURNING user_id",
                        (f"operator{i}", password_hash))
            user_id = cur.fetchone()[0]
            operator_users.append(user_id)
            cur.execute("INSERT INTO operator (user_id, full_name, phone) VALUES (%s, %s, %s)",
                        (user_id, fake.name(), "+380" + str(random.randint(500000000, 999999999))))

        # Магазини
        print("Магазини...")
        merchants = []  # (merchant_id, user_id, tariff, вага)
        tax_codes = random.sample(range(10000000, 99999999), MERCHANTS)
        for i in range(MERCHANTS):
            name = SHOP_NAMES[i % len(SHOP_NAMES)]
            tariff_index = random.choices(range(len(TARIFFS)), weights=[t[4] for t in TARIFFS])[0]
            cur.execute("INSERT INTO app_user (login, password_hash, role, created_at) "
                        "VALUES (%s, %s, 'merchant', %s) RETURNING user_id",
                        (f"shop{i + 1:02d}", password_hash, NOW - timedelta(days=DAYS + random.randint(10, 300))))
            user_id = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO merchant (user_id, tariff_id, name, tax_code, website, contact_name,
                                      phone, email, iban, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING merchant_id
            """, (
                user_id, tariff_index + 1, name, str(tax_codes[i]),
                f"https://{slug(name)}.com.ua", fake.name(),
                "+380" + str(random.randint(500000000, 999999999)),
                f"info@{slug(name)}.com.ua",
                "UA" + "".join(random.choices("0123456789", k=27)),
                NOW - timedelta(days=DAYS + random.randint(10, 300)),
            ))
            merchant_id = cur.fetchone()[0]
            # великі і малі магазини: у великих платежів значно більше
            weight = random.lognormvariate(0, 0.8)
            merchants.append((merchant_id, user_id, TARIFFS[tariff_index], weight))

        # Покупці і картки
        print("Покупці і картки...")
        with cur.copy("COPY customer (full_name, email, phone, created_at) FROM STDIN") as copy:
            for _ in range(CUSTOMERS):
                copy.write_row((fake.name(), fake.unique.email(),
                                "+380" + str(random.randint(500000000, 999999999)),
                                NOW - timedelta(days=random.randint(0, DAYS + 200))))

        cards_by_customer = {}
        card_id = 0
        with cur.copy("COPY card (customer_id, card_mask, payment_system, exp_month, exp_year) FROM STDIN") as copy:
            for customer_id in range(1, CUSTOMERS + 1):
                for _ in range(random.choices([1, 2], weights=[75, 25])[0]):
                    prefix, system = random.choice(BINS)
                    mask = f"{prefix}** **** {random.randint(0, 9999):04d}"
                    copy.write_row((customer_id, mask, system, random.randint(1, 12), random.randint(2026, 2031)))
                    card_id += 1
                    cards_by_customer.setdefault(customer_id, []).append(card_id)

        # Платежі
        print("Платежі...")
        weights = [m[3] for m in merchants]
        payments = []
        for _ in range(PAYMENTS):
            merchant = random.choices(merchants, weights=weights)[0]
            customer_id = random.randint(1, CUSTOMERS)
            day_start = (NOW - timedelta(days=random.randint(0, DAYS))).replace(hour=0, minute=0, second=0, microsecond=0)
            created_at = random_time_in_day(day_start)
            if created_at > NOW:
                created_at = NOW - timedelta(minutes=random.randint(1, 600))
            amount = money(min(max(random.lognormvariate(6.6, 0.9), 20), 60000))
            payments.append({
                "merchant": merchant,
                "customer_id": customer_id,
                "card_id": random.choice(cards_by_customer[customer_id]),
                "amount": amount,
                "fee": calc_fee(amount, merchant[2]),
                "created_at": created_at,
            })

        payments.sort(key=lambda p: p["created_at"])

        order_counter = {}
        history = []
        refunds = []
        for payment_id, p in enumerate(payments, start=1):
            merchant_id = p["merchant"][0]
            order_counter[merchant_id] = order_counter.get(merchant_id, 0) + 1
            p["order_ref"] = f"ORD-{order_counter[merchant_id]:06d}"

            t = p["created_at"]
            history.append((payment_id, None, "created", t, None))
            age = NOW - t

            if age < timedelta(minutes=2):
                p["status"] = random.choice(["created", "processing"])
                if p["status"] == "processing":
                    history.append((payment_id, "created", "processing", t + timedelta(seconds=2), None))
                p["updated_at"] = history[-1][3]
                continue

            t_proc = t + timedelta(seconds=random.randint(2, 10))
            t_final = t_proc + timedelta(seconds=random.randint(3, 40))
            history.append((payment_id, "created", "processing", t_proc, None))

            if random.random() < 0.07:
                p["status"] = "declined"
                history.append((payment_id, "processing", "declined", t_final, random.choice(DECLINE_REASONS)))
                p["updated_at"] = t_final
                continue

            p["status"] = "paid"
            history.append((payment_id, "processing", "paid", t_final, None))
            p["updated_at"] = t_final

            # Повернення для частини оплачених платежів
            if age > timedelta(days=2) and random.random() < 0.04:
                refund_time = t_final + timedelta(hours=random.randint(2, 24 * min(14, age.days)))
                if refund_time > NOW:
                    refund_time = NOW - timedelta(hours=1)
                full = random.random() < 0.6
                amount = p["amount"] if full else money(p["amount"] * Decimal(random.uniform(0.1, 0.7)))
                if NOW - refund_time < timedelta(days=2):
                    status = "requested"
                else:
                    status = random.choices(["completed", "rejected"], weights=[92, 8])[0]
                refunds.append({
                    "payment_id": payment_id, "payment": p, "amount": amount,
                    "full": full, "status": status, "created_at": refund_time,
                    "created_by": p["merchant"][1],
                    "processed_at": refund_time + timedelta(hours=random.randint(1, 30)) if status != "requested" else None,
                })

        refunds.sort(key=lambda r: r["created_at"])
        for refund_id, r in enumerate(refunds, start=1):
            if r["status"] != "completed":
                continue
            p = r["payment"]
            new_status = "refunded" if r["full"] else "partially_refunded"
            history.append((r["payment_id"], p["status"], new_status, r["processed_at"], f"Повернення #{refund_id}"))
            p["status"] = new_status
            p["updated_at"] = r["processed_at"]

        # Під час масового завантаження вимикаємо тригери: статуси й історію вже згенеровано
        cur.execute("ALTER TABLE payment DISABLE TRIGGER USER")

        with cur.copy("COPY payment (merchant_id, customer_id, card_id, order_ref, amount, fee, currency, "
                      "status, description, created_at, updated_at) FROM STDIN") as copy:
            for p in payments:
                copy.write_row((p["merchant"][0], p["customer_id"], p["card_id"], p["order_ref"],
                                p["amount"], p["fee"], "UAH", p["status"],
                                f"Оплата замовлення {p['order_ref']}", p["created_at"], p["updated_at"]))

        cur.execute("ALTER TABLE payment ENABLE TRIGGER USER")

        print("Історія статусів і повернення...")
        with cur.copy("COPY payment_status_history (payment_id, old_status, new_status, changed_at, changed_by, comment) "
                      "FROM STDIN") as copy:
            for payment_id, old, new, changed_at, comment in history:
                changed_by = random.choice(operator_users) if comment and comment.startswith("Повернення") else None
                copy.write_row((payment_id, old, new, changed_at, changed_by, comment))

        with cur.copy("COPY refund (payment_id, amount, reason, status, created_at, created_by, processed_at) "
                      "FROM STDIN") as copy:
            for r in refunds:
                copy.write_row((r["payment_id"], r["amount"], random.choice(REFUND_REASONS), r["status"],
                                r["created_at"], r["created_by"], r["processed_at"]))

        # Щомісячні виплати через функцію create_payout()
        print("Виплати...")
        first_day = (NOW - timedelta(days=DAYS)).date().replace(day=1)
        current_month = NOW.date().replace(day=1)
        month = first_day
        while month < current_month:
            next_month = (month + timedelta(days=32)).replace(day=1)
            period_to = next_month - timedelta(days=1)
            for merchant_id, _, _, _ in merchants:
                cur.execute("SAVEPOINT sp")
                try:
                    cur.execute("SELECT create_payout(%s, %s, %s, %s)",
                                (merchant_id, month, period_to, random.choice(operator_users)))
                    payout_id = cur.fetchone()[0]
                    status = "sent" if next_month == current_month else "paid"
                    created_at = datetime.combine(next_month, datetime.min.time()).astimezone() + \
                        timedelta(days=random.randint(0, 2), hours=random.randint(9, 17))
                    cur.execute("UPDATE payout SET status = %s, created_at = %s WHERE payout_id = %s",
                                (status, created_at, payout_id))
                    cur.execute("RELEASE SAVEPOINT sp")
                except psycopg.errors.RaiseException:
                    cur.execute("ROLLBACK TO SAVEPOINT sp")
            month = next_month

        conn.commit()
        cur.execute("ANALYZE")

        for table in ["merchant", "customer", "card", "payment", "payment_status_history", "refund", "payout"]:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            print(f"{table:<25}{cur.fetchone()[0]:>8}")

    print(f"\nГотово. Логіни: operator1..operator{OPERATORS}, shop01..shop{MERCHANTS:02d}, пароль: {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()