# PayFlow

Модуль обліку онлайн-платежів інтернет-магазинів платіжного сервісу PayFlow.
Курсовий проєкт з дисципліни «Засоби програмування баз даних та знань».

Стек: PostgreSQL, Python (FastAPI, SQLAlchemy), React (Vite).

## Структура

```
database/   SQL-скрипти: таблиці, функції і тригери, представлення, ролі
backend/    REST API на FastAPI
frontend/   вебінтерфейс на React
scripts/    генерація тестових даних і імпорт платежів з CSV
tests/      автоматичні тести (pytest)
```

## Розгортання

1. Встановити PostgreSQL 16+, Python 3.12+ і Node.js 20+.
2. Створити базу `payflow` і виконати скрипти в такому порядку:
   ```
   psql -U postgres -d payflow -f database/schema.sql
   psql -U postgres -d payflow -f database/functions.sql
   psql -U postgres -d payflow -f database/views.sql
   ```
3. Заповнити базу тестовими даними:
   ```
   python -m pip install -r backend/requirements.txt faker
   python scripts/generate_data.py
   ```
4. Створити ролі і права доступу:
   ```
   psql -U postgres -d payflow -f database/roles.sql
   ```
5. Скопіювати `backend/.env.example` у `backend/.env` і вказати свої паролі.
6. Запустити бекенд (з папки `backend`):
   ```
   python -m uvicorn app.main:app --reload
   ```
7. Запустити фронтенд (з папки `frontend`):
   ```
   npm install
   npm run dev
   ```
   Інтерфейс відкривається за адресою http://localhost:5173, документація API за адресою http://127.0.0.1:8000/docs.

## Імпорт платежів з CSV

```
python scripts/import_csv.py scripts/sample_import.csv --merchant shop05 --dry-run
python scripts/import_csv.py scripts/sample_import.csv --merchant shop05
```

## Тести

```
python -m pytest -v
```

На Windows 11 з увімкненим Smart App Control pip.exe, uvicorn.exe і pytest.exe можуть блокуватись,
тому всі Python-команди тут запускаються через `python -m`. Якщо блокуються скомпільовані модулі
SQLAlchemy (`_row_cy...pyd`), їх можна видалити з папки `site-packages/sqlalchemy`: бібліотека
працює і на звичайних Python-модулях.

## Тестові облікові записи

Оператор: `operator1`, магазин: `shop05`, пароль `payflow123`.
