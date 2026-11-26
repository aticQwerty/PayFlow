"""Схеми Pydantic для запитів і відповідей API"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PaymentStatus = Literal["created", "processing", "paid", "declined", "partially_refunded", "refunded"]
RefundStatus = Literal["requested", "completed", "rejected"]
PayoutStatus = Literal["created", "sent", "paid"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Авторизація ----------

class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    user_id: int
    login: str
    role: str
    display_name: str
    merchant_id: int | None = None
    operator_id: int | None = None


# ---------- Платежі ----------

class PaymentListItem(ORM):
    payment_id: int
    created_at: datetime
    order_ref: str
    merchant_id: int
    merchant_name: str
    customer_name: str | None
    customer_email: str
    card_mask: str
    payment_system: str
    amount: Decimal
    fee: Decimal
    currency: str
    status: str


class PaymentPage(BaseModel):
    items: list[PaymentListItem]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int]


class HistoryItem(BaseModel):
    old_status: str | None
    new_status: str
    changed_at: datetime
    changed_by_login: str | None
    comment: str | None


class RefundItem(ORM):
    refund_id: int
    amount: Decimal
    reason: str
    status: str
    created_at: datetime
    processed_at: datetime | None


class PaymentDetail(PaymentListItem):
    description: str | None
    refunded_amount: Decimal
    refundable_amount: Decimal
    history: list[HistoryItem]
    refunds: list[RefundItem]


class StatusChangeIn(BaseModel):
    status: PaymentStatus
    comment: str | None = Field(default=None, max_length=255)


class RefundCreateIn(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    reason: str = Field(min_length=3, max_length=255)


# ---------- Повернення ----------

class RefundListItem(ORM):
    refund_id: int
    created_at: datetime
    processed_at: datetime | None
    status: str
    amount: Decimal
    reason: str
    payment_id: int
    order_ref: str
    payment_amount: Decimal
    merchant_id: int
    merchant_name: str
    customer_email: str


class RefundPage(BaseModel):
    items: list[RefundListItem]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int]


class RefundProcessIn(BaseModel):
    approve: bool


# ---------- Виплати ----------

class PayoutItemOut(BaseModel):
    payout_id: int
    merchant_id: int
    merchant_name: str
    period_from: date
    period_to: date
    gross_amount: Decimal
    fee_amount: Decimal
    refund_amount: Decimal
    net_amount: Decimal
    status: str
    created_at: datetime
    payments_count: int


class PayoutPage(BaseModel):
    items: list[PayoutItemOut]
    total: int
    page: int
    page_size: int


class PayoutGenerateIn(BaseModel):
    month: date
    merchant_id: int | None = None


class PayoutGenerateOut(BaseModel):
    created: int
    skipped: int


class PayoutStatusIn(BaseModel):
    status: Literal["sent", "paid"]


# ---------- Магазини і тарифи ----------

class MerchantShort(ORM):
    merchant_id: int
    name: str


class MerchantListItem(BaseModel):
    merchant_id: int
    name: str
    website: str | None
    tariff_name: str
    is_active: bool
    total_count: int
    turnover: Decimal
    decline_rate: Decimal | None
    refund_amount: Decimal


class TariffOut(ORM):
    tariff_id: int
    name: str
    percent_fee: Decimal
    fixed_fee: Decimal
    min_fee: Decimal
    is_active: bool


class MerchantDetail(ORM):
    merchant_id: int
    name: str
    tax_code: str
    website: str | None
    contact_name: str | None
    phone: str | None
    email: str | None
    iban: str | None
    is_active: bool
    created_at: datetime
    tariff: TariffOut


class MerchantContactsIn(BaseModel):
    website: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=150)


class MerchantUpdateIn(MerchantContactsIn):
    tariff_id: int | None = None
    is_active: bool | None = None


class TariffListItem(TariffOut):
    merchants_count: int


class TariffUpdateIn(BaseModel):
    percent_fee: Decimal = Field(ge=0, lt=100, max_digits=5, decimal_places=2)
    fixed_fee: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    min_fee: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    is_active: bool


# ---------- Огляд і звіти ----------

class Kpi(BaseModel):
    turnover: Decimal
    success_count: int
    total_count: int
    declined_count: int
    fee_amount: Decimal
    refund_amount: Decimal


class DailyPoint(BaseModel):
    day: date
    turnover: Decimal
    success_count: int
    declined_count: int


class TopMerchant(BaseModel):
    merchant_id: int
    merchant_name: str
    turnover: Decimal
    success_count: int


class DashboardOut(BaseModel):
    date_from: date
    date_to: date
    current: Kpi
    previous: Kpi
    series: list[DailyPoint]
    top_merchants: list[TopMerchant]
    pending_refunds: int
    recent_payments: list[PaymentListItem]


class TurnoverRow(BaseModel):
    key: str
    label: str
    total_count: int
    success_count: int
    declined_count: int
    turnover: Decimal
    fee_amount: Decimal
    refund_amount: Decimal
    net_amount: Decimal


class RefundReasonRow(BaseModel):
    reason: str
    refund_count: int
    refund_amount: Decimal
