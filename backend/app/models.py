"""
Моделі SQLAlchemy.

Структуру таблиць створює database/schema.sql, тому тут моделі тільки
описують вже існуючі таблиці. create_all() не використовується.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Numeric, SmallInteger, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Tariff(Base):
    __tablename__ = "tariff"

    tariff_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    percent_fee: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    fixed_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")
    min_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")
    is_active: Mapped[bool] = mapped_column(server_default="true")


class AppUser(Base):
    __tablename__ = "app_user"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(50))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(server_default="true")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Operator(Base):
    __tablename__ = "operator"

    operator_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.user_id"))
    full_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))


class Merchant(Base):
    __tablename__ = "merchant"

    merchant_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.user_id"))
    tariff_id: Mapped[int] = mapped_column(ForeignKey("tariff.tariff_id"))
    name: Mapped[str] = mapped_column(String(150))
    tax_code: Mapped[str] = mapped_column(String(10))
    website: Mapped[str | None] = mapped_column(String(200))
    contact_name: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(150))
    iban: Mapped[str | None] = mapped_column(String(29))
    is_active: Mapped[bool] = mapped_column(server_default="true")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    tariff: Mapped[Tariff] = relationship()


class Customer(Base):
    __tablename__ = "customer"

    customer_id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Card(Base):
    __tablename__ = "card"

    card_id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.customer_id"))
    card_mask: Mapped[str] = mapped_column(String(19))
    payment_system: Mapped[str] = mapped_column(String(20))
    exp_month: Mapped[int] = mapped_column(SmallInteger)
    exp_year: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Payment(Base):
    __tablename__ = "payment"

    payment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchant.merchant_id"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.customer_id"))
    card_id: Mapped[int] = mapped_column(ForeignKey("card.card_id"))
    order_ref: Mapped[str] = mapped_column(String(50))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default="0")
    currency: Mapped[str] = mapped_column(String(3), server_default="UAH")
    status: Mapped[str] = mapped_column(String(20), server_default="created")
    description: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PaymentStatusHistory(Base):
    __tablename__ = "payment_status_history"

    history_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payment.payment_id"))
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.user_id"))
    comment: Mapped[str | None] = mapped_column(String(255))


class Refund(Base):
    __tablename__ = "refund"

    refund_id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payment.payment_id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), server_default="requested")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.user_id"))
    processed_at: Mapped[datetime | None]


class Payout(Base):
    __tablename__ = "payout"

    payout_id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchant.merchant_id"))
    period_from: Mapped[date]
    period_to: Mapped[date]
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    net_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(20), server_default="created")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.user_id"))


class PayoutItem(Base):
    __tablename__ = "payout_item"

    payout_id: Mapped[int] = mapped_column(ForeignKey("payout.payout_id"), primary_key=True)
    payment_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("payment.payment_id"), primary_key=True)


# Представлення (VIEW) з views.sql. Для SQLAlchemy це звичайна таблиця тільки для читання

class PaymentListView(Base):
    __tablename__ = "v_payment_list"

    payment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime]
    order_ref: Mapped[str]
    merchant_id: Mapped[int]
    merchant_name: Mapped[str]
    customer_id: Mapped[int]
    customer_name: Mapped[str | None]
    customer_email: Mapped[str]
    card_mask: Mapped[str]
    payment_system: Mapped[str]
    amount: Mapped[Decimal]
    fee: Mapped[Decimal]
    currency: Mapped[str]
    status: Mapped[str]
    description: Mapped[str | None]


class DailyPaymentsView(Base):
    __tablename__ = "v_daily_payments"

    day: Mapped[date] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(primary_key=True)
    merchant_name: Mapped[str]
    total_count: Mapped[int]
    success_count: Mapped[int]
    declined_count: Mapped[int]
    turnover: Mapped[Decimal]
    fee_amount: Mapped[Decimal]


class MerchantSummaryView(Base):
    __tablename__ = "v_merchant_summary"

    merchant_id: Mapped[int] = mapped_column(primary_key=True)
    merchant_name: Mapped[str]
    tariff_name: Mapped[str]
    total_count: Mapped[int]
    success_count: Mapped[int]
    declined_count: Mapped[int]
    decline_rate: Mapped[Decimal | None]
    turnover: Mapped[Decimal]
    fee_amount: Mapped[Decimal]
    refund_count: Mapped[int]
    refund_amount: Mapped[Decimal]


class RefundReportView(Base):
    __tablename__ = "v_refund_report"

    refund_id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime]
    processed_at: Mapped[datetime | None]
    status: Mapped[str]
    amount: Mapped[Decimal]
    reason: Mapped[str]
    payment_id: Mapped[int] = mapped_column(BigInteger)
    order_ref: Mapped[str]
    payment_amount: Mapped[Decimal]
    merchant_id: Mapped[int]
    merchant_name: Mapped[str]
    customer_email: Mapped[str]
