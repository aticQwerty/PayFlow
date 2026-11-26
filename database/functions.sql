-- PayFlow: функції і тригери (PL/pgSQL)
-- Запускати після schema.sql

-- Розрахунок комісії за тарифом магазину
CREATE OR REPLACE FUNCTION calc_fee(p_merchant_id INTEGER, p_amount NUMERIC)
RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT GREATEST(ROUND(p_amount * t.percent_fee / 100 + t.fixed_fee, 2), t.min_fee)
    FROM merchant m
    JOIN tariff t ON t.tariff_id = m.tariff_id
    WHERE m.merchant_id = p_merchant_id;
$$;


-- Які переходи між статусами платежу дозволені
CREATE OR REPLACE FUNCTION is_valid_transition(p_old VARCHAR, p_new VARCHAR)
RETURNS BOOLEAN
LANGUAGE sql IMMUTABLE AS $$
    SELECT (p_old, p_new) IN (
        ('created',            'processing'),
        ('created',            'declined'),
        ('processing',         'paid'),
        ('processing',         'declined'),
        ('declined',           'processing'),
        ('paid',               'partially_refunded'),
        ('paid',               'refunded'),
        ('partially_refunded', 'refunded')
    );
$$;


-- Перед вставкою або зміною платежу:
-- новий платіж завжди в статусі created, комісія рахується автоматично,
-- сума після створення не змінюється, статус змінюється тільки за схемою
CREATE OR REPLACE FUNCTION trg_payment_before()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'created' THEN
            RAISE EXCEPTION 'Новий платіж повинен мати статус created';
        END IF;
        NEW.fee := calc_fee(NEW.merchant_id, NEW.amount);
    ELSE
        IF NEW.amount <> OLD.amount THEN
            RAISE EXCEPTION 'Суму платежу не можна змінювати';
        END IF;
        IF NEW.status <> OLD.status AND NOT is_valid_transition(OLD.status, NEW.status) THEN
            RAISE EXCEPTION 'Недопустимий перехід статусу: % -> %', OLD.status, NEW.status;
        END IF;
    END IF;

    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS payment_before ON payment;
CREATE TRIGGER payment_before
BEFORE INSERT OR UPDATE ON payment
FOR EACH ROW EXECUTE FUNCTION trg_payment_before();


-- Після вставки або зміни статусу пишемо запис в історію.
-- Хто змінив і коментар беруться з параметрів сесії, які ставить change_payment_status()
CREATE OR REPLACE FUNCTION trg_payment_history()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' OR NEW.status <> OLD.status THEN
        INSERT INTO payment_status_history (payment_id, old_status, new_status, changed_by, comment)
        VALUES (
            NEW.payment_id,
            CASE WHEN TG_OP = 'UPDATE' THEN OLD.status END,
            NEW.status,
            NULLIF(current_setting('payflow.user_id', true), '')::INTEGER,
            NULLIF(current_setting('payflow.comment', true), '')
        );
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS payment_history ON payment;
CREATE TRIGGER payment_history
AFTER INSERT OR UPDATE OF status ON payment
FOR EACH ROW EXECUTE FUNCTION trg_payment_history();


-- Зміна статусу платежу із записом, хто і чому змінив
CREATE OR REPLACE FUNCTION change_payment_status(
    p_payment_id  BIGINT,
    p_new_status  VARCHAR,
    p_user_id     INTEGER DEFAULT NULL,
    p_comment     VARCHAR DEFAULT NULL
)
RETURNS VOID
LANGUAGE plpgsql AS $$
BEGIN
    PERFORM set_config('payflow.user_id', COALESCE(p_user_id::TEXT, ''), true);
    PERFORM set_config('payflow.comment', COALESCE(p_comment, ''), true);

    UPDATE payment SET status = p_new_status WHERE payment_id = p_payment_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Платіж % не знайдено', p_payment_id;
    END IF;

    PERFORM set_config('payflow.user_id', '', true);
    PERFORM set_config('payflow.comment', '', true);
END;
$$;


-- Запит на повернення коштів.
-- Можна тільки для оплачених платежів і не більше, ніж сума платежу
CREATE OR REPLACE FUNCTION create_refund(
    p_payment_id  BIGINT,
    p_amount      NUMERIC,
    p_reason      VARCHAR,
    p_user_id     INTEGER DEFAULT NULL
)
RETURNS INTEGER
LANGUAGE plpgsql AS $$
DECLARE
    v_payment    payment%ROWTYPE;
    v_refunded   NUMERIC;
    v_refund_id  INTEGER;
BEGIN
    SELECT * INTO v_payment FROM payment WHERE payment_id = p_payment_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Платіж % не знайдено', p_payment_id;
    END IF;

    IF v_payment.status NOT IN ('paid', 'partially_refunded') THEN
        RAISE EXCEPTION 'Повернення можливе тільки для оплаченого платежу, поточний статус: %', v_payment.status;
    END IF;

    SELECT COALESCE(SUM(amount), 0) INTO v_refunded
    FROM refund
    WHERE payment_id = p_payment_id AND status <> 'rejected';

    IF v_refunded + p_amount > v_payment.amount THEN
        RAISE EXCEPTION 'Сума повернень % перевищує суму платежу %', v_refunded + p_amount, v_payment.amount;
    END IF;

    INSERT INTO refund (payment_id, amount, reason, created_by)
    VALUES (p_payment_id, p_amount, p_reason, p_user_id)
    RETURNING refund_id INTO v_refund_id;

    RETURN v_refund_id;
END;
$$;


-- Обробка повернення оператором: підтвердити або відхилити.
-- Після підтвердження платіж переходить у refunded або partially_refunded
CREATE OR REPLACE FUNCTION process_refund(
    p_refund_id  INTEGER,
    p_approve    BOOLEAN,
    p_user_id    INTEGER DEFAULT NULL
)
RETURNS VOID
LANGUAGE plpgsql AS $$
DECLARE
    v_refund    refund%ROWTYPE;
    v_total     NUMERIC;
    v_amount    NUMERIC;
BEGIN
    SELECT * INTO v_refund FROM refund WHERE refund_id = p_refund_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Повернення % не знайдено', p_refund_id;
    END IF;
    IF v_refund.status <> 'requested' THEN
        RAISE EXCEPTION 'Повернення % вже оброблене', p_refund_id;
    END IF;

    IF NOT p_approve THEN
        UPDATE refund SET status = 'rejected', processed_at = now() WHERE refund_id = p_refund_id;
        RETURN;
    END IF;

    UPDATE refund SET status = 'completed', processed_at = now() WHERE refund_id = p_refund_id;

    SELECT COALESCE(SUM(amount), 0) INTO v_total
    FROM refund
    WHERE payment_id = v_refund.payment_id AND status = 'completed';

    SELECT amount INTO v_amount FROM payment WHERE payment_id = v_refund.payment_id;

    PERFORM change_payment_status(
        v_refund.payment_id,
        CASE WHEN v_total >= v_amount THEN 'refunded' ELSE 'partially_refunded' END,
        p_user_id,
        'Повернення #' || p_refund_id
    );
END;
$$;


-- Формування виплати магазину за завершений період.
-- У виплату йдуть оплачені платежі, які ще не були виплачені
CREATE OR REPLACE FUNCTION create_payout(
    p_merchant_id  INTEGER,
    p_from         DATE,
    p_to           DATE,
    p_user_id      INTEGER DEFAULT NULL
)
RETURNS INTEGER
LANGUAGE plpgsql AS $$
DECLARE
    v_payout_id  INTEGER;
BEGIN
    IF p_to >= CURRENT_DATE THEN
        RAISE EXCEPTION 'Виплату можна сформувати тільки за період, який вже закінчився';
    END IF;

    INSERT INTO payout (merchant_id, period_from, period_to, created_by)
    VALUES (p_merchant_id, p_from, p_to, p_user_id)
    RETURNING payout_id INTO v_payout_id;

    INSERT INTO payout_item (payout_id, payment_id)
    SELECT v_payout_id, p.payment_id
    FROM payment p
    WHERE p.merchant_id = p_merchant_id
      AND p.status IN ('paid', 'partially_refunded', 'refunded')
      AND p.created_at >= p_from
      AND p.created_at <  p_to + 1
      AND NOT EXISTS (SELECT 1 FROM payout_item pi WHERE pi.payment_id = p.payment_id);

    IF NOT FOUND THEN
        RAISE EXCEPTION 'За цей період немає платежів для виплати';
    END IF;

    UPDATE payout po
    SET gross_amount  = s.gross,
        fee_amount    = s.fee,
        refund_amount = s.refunds,
        net_amount    = s.gross - s.fee - s.refunds
    FROM (
        SELECT SUM(p.amount)                AS gross,
               SUM(p.fee)                   AS fee,
               COALESCE(SUM(r.refunded), 0) AS refunds
        FROM payout_item pi
        JOIN payment p ON p.payment_id = pi.payment_id
        LEFT JOIN (
            SELECT payment_id, SUM(amount) AS refunded
            FROM refund
            WHERE status = 'completed'
            GROUP BY payment_id
        ) r ON r.payment_id = p.payment_id
        WHERE pi.payout_id = v_payout_id
    ) s
    WHERE po.payout_id = v_payout_id;

    RETURN v_payout_id;
END;
$$;