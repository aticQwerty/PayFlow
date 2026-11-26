-- PayFlow: модуль обліку онлайн-платежів інтернет-магазинів
-- Схема бази даних (PostgreSQL)

-- Тарифи комісії PayFlow
CREATE TABLE tariff (
    tariff_id    INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         VARCHAR(50)   NOT NULL UNIQUE,
    percent_fee  NUMERIC(5,2)  NOT NULL CHECK (percent_fee >= 0 AND percent_fee < 100),
    fixed_fee    NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (fixed_fee >= 0),
    min_fee      NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (min_fee >= 0),
    is_active    BOOLEAN       NOT NULL DEFAULT TRUE
);

-- Облікові записи для входу в систему
CREATE TABLE app_user (
    user_id        INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login          VARCHAR(50)  NOT NULL UNIQUE,
    password_hash  TEXT         NOT NULL,
    role           VARCHAR(20)  NOT NULL CHECK (role IN ('operator', 'merchant')),
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Співробітники PayFlow
CREATE TABLE operator (
    operator_id  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      INTEGER      NOT NULL UNIQUE REFERENCES app_user (user_id),
    full_name    VARCHAR(100) NOT NULL,
    phone        VARCHAR(20)
);

-- Інтернет-магазини, підключені до PayFlow
CREATE TABLE merchant (
    merchant_id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       INTEGER      NOT NULL UNIQUE REFERENCES app_user (user_id),
    tariff_id     INTEGER      NOT NULL REFERENCES tariff (tariff_id),
    name          VARCHAR(150) NOT NULL,
    tax_code      VARCHAR(10)  NOT NULL UNIQUE CHECK (tax_code ~ '^[0-9]{8,10}$'),
    website       VARCHAR(200),
    contact_name  VARCHAR(100),
    phone         VARCHAR(20),
    email         VARCHAR(150),
    iban          VARCHAR(29)  CHECK (iban ~ '^UA[0-9]{27}$'),
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Покупці інтернет-магазинів
CREATE TABLE customer (
    customer_id  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name    VARCHAR(100),
    email        VARCHAR(150) NOT NULL UNIQUE,
    phone        VARCHAR(20),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Картки покупців (повний номер не зберігається, тільки маска)
CREATE TABLE card (
    card_id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id     INTEGER     NOT NULL REFERENCES customer (customer_id) ON DELETE CASCADE,
    card_mask       VARCHAR(19) NOT NULL CHECK (card_mask ~ '^[0-9]{4} [0-9]{2}\*\* \*\*\*\* [0-9]{4}$'),
    payment_system  VARCHAR(20) NOT NULL CHECK (payment_system IN ('Visa', 'Mastercard')),
    exp_month       SMALLINT    NOT NULL CHECK (exp_month BETWEEN 1 AND 12),
    exp_year        SMALLINT    NOT NULL CHECK (exp_year BETWEEN 2020 AND 2100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- потрібен для складеного зовнішнього ключа в payment
    UNIQUE (card_id, customer_id)
);

-- Платежі
CREATE TABLE payment (
    payment_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    merchant_id  INTEGER       NOT NULL REFERENCES merchant (merchant_id),
    customer_id  INTEGER       NOT NULL REFERENCES customer (customer_id),
    card_id      INTEGER       NOT NULL,
    order_ref    VARCHAR(50)   NOT NULL,
    amount       NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    fee          NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (fee >= 0),
    currency     CHAR(3)       NOT NULL DEFAULT 'UAH',
    status       VARCHAR(20)   NOT NULL DEFAULT 'created'
                 CHECK (status IN ('created', 'processing', 'paid', 'declined',
                                   'partially_refunded', 'refunded')),
    description  VARCHAR(255),
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    -- один номер замовлення в межах магазину
    UNIQUE (merchant_id, order_ref),
    -- картка повинна належати саме цьому покупцю
    FOREIGN KEY (card_id, customer_id) REFERENCES card (card_id, customer_id)
);

-- Історія змін статусу платежу (заповнюється тригером)
CREATE TABLE payment_status_history (
    history_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id  BIGINT       NOT NULL REFERENCES payment (payment_id) ON DELETE CASCADE,
    old_status  VARCHAR(20),
    new_status  VARCHAR(20)  NOT NULL,
    changed_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    changed_by  INTEGER      REFERENCES app_user (user_id),
    comment     VARCHAR(255)
);

-- Повернення коштів покупцю
CREATE TABLE refund (
    refund_id     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payment_id    BIGINT        NOT NULL REFERENCES payment (payment_id),
    amount        NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    reason        VARCHAR(255)  NOT NULL,
    status        VARCHAR(20)   NOT NULL DEFAULT 'requested'
                  CHECK (status IN ('requested', 'completed', 'rejected')),
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    created_by    INTEGER       REFERENCES app_user (user_id),
    processed_at  TIMESTAMPTZ
);

-- Виплати магазинам за період
CREATE TABLE payout (
    payout_id      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    merchant_id    INTEGER       NOT NULL REFERENCES merchant (merchant_id),
    period_from    DATE          NOT NULL,
    period_to      DATE          NOT NULL,
    gross_amount   NUMERIC(14,2) NOT NULL DEFAULT 0,
    fee_amount     NUMERIC(14,2) NOT NULL DEFAULT 0,
    refund_amount  NUMERIC(14,2) NOT NULL DEFAULT 0,
    net_amount     NUMERIC(14,2) NOT NULL DEFAULT 0,
    status         VARCHAR(20)   NOT NULL DEFAULT 'created'
                   CHECK (status IN ('created', 'sent', 'paid')),
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    created_by     INTEGER       REFERENCES app_user (user_id),
    CHECK (period_to >= period_from),
    UNIQUE (merchant_id, period_from, period_to)
);

-- Які платежі увійшли у виплату (один платіж може бути виплачений лише раз)
CREATE TABLE payout_item (
    payout_id   INTEGER NOT NULL REFERENCES payout (payout_id) ON DELETE CASCADE,
    payment_id  BIGINT  NOT NULL UNIQUE REFERENCES payment (payment_id),
    PRIMARY KEY (payout_id, payment_id)
);

-- Індекси для фільтрів і звітів
CREATE INDEX idx_payment_merchant_date ON payment (merchant_id, created_at);
CREATE INDEX idx_payment_status        ON payment (status);
CREATE INDEX idx_payment_customer      ON payment (customer_id);
CREATE INDEX idx_history_payment       ON payment_status_history (payment_id);
CREATE INDEX idx_refund_payment        ON refund (payment_id);
CREATE INDEX idx_card_customer         ON card (customer_id);