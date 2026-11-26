"""
Підключення до PostgreSQL.

Для кожної ролі окремий пул з'єднань під своїм користувачем бази:
  auth     - тільки перевірка логіна;
  operator - співробітник PayFlow;
  merchant - інтернет-магазин.
Тому навіть помилка в коді бекенду не дасть магазину зробити те,
на що в його ролі немає прав у самій базі.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from . import config


def _make_engine(user: str, password: str):
    url = URL.create(
        "postgresql+psycopg",
        username=user,
        password=password,
        host=config.DB_HOST,
        port=config.DB_PORT,
        database=config.DB_NAME,
    )
    return create_engine(url, pool_size=5, pool_pre_ping=True)


engines = {role: _make_engine(user, password) for role, (user, password) in config.DB_USERS.items()}

session_factories = {
    role: sessionmaker(bind=engine, expire_on_commit=False)
    for role, engine in engines.items()
}
