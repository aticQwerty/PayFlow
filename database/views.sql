-- PayFlow: представлення для звітів і списків
-- Запускати після functions.sql

-- Список платежів з назвою магазину, покупцем і карткою (для сторінки платежів)
CREATE OR REPLACE VIEW v_payment_list AS
SELECT p.payment_id,
       p.created_at,
       p.order_ref,
       m.merchant_id,
       m.name          AS merchant_name,
       c.customer_id,
       c.full_name     AS customer_name,
       c.email         AS customer_email,
       cd.card_mask,
       cd.payment_system,
       p.amount,
       p.fee,
       p.currency,
       p.status,
       p.description
FROM payment p
JOIN merchant m  ON m.merchant_id  = p.merchant_id
JOIN customer c  ON c.customer_id  = p.customer_id
JOIN card     cd ON cd.card_id     = p.card_id;


-- Платежі по днях і магазинах (звіт "Динаміка платежів" і оборот за період)
CREATE OR REPLACE VIEW v_daily_payments AS
SELECT p.created_at::date AS day,
       m.merchant_id,
       m.name AS merchant_name,
       COUNT(*) AS total_count,
       COUNT(*) FILTER (WHERE p.status IN ('paid', 'partially_refunded', 'refunded')) AS success_count,
       COUNT(*) FILTER (WHERE p.status = 'declined') AS declined_count,
       COALESCE(SUM(p.amount) FILTER (WHERE p.status IN ('paid', 'partially_refunded', 'refunded')), 0) AS turnover,
       COALESCE(SUM(p.fee)    FILTER (WHERE p.status IN ('paid', 'partially_refunded', 'refunded')), 0) AS fee_amount
FROM payment p
JOIN merchant m ON m.merchant_id = p.merchant_id
GROUP BY p.created_at::date, m.merchant_id, m.name;


-- Підсумки по магазинах: оборот, комісія PayFlow, повернення, частка відхилених
CREATE OR REPLACE VIEW v_merchant_summary AS
WITH pay AS (
    SELECT merchant_id,
           COUNT(*) AS total_count,
           COUNT(*) FILTER (WHERE status IN ('paid', 'partially_refunded', 'refunded')) AS success_count,
           COUNT(*) FILTER (WHERE status = 'declined') AS declined_count,
           COALESCE(SUM(amount) FILTER (WHERE status IN ('paid', 'partially_refunded', 'refunded')), 0) AS turnover,
           COALESCE(SUM(fee)    FILTER (WHERE status IN ('paid', 'partially_refunded', 'refunded')), 0) AS fee_amount
    FROM payment
    GROUP BY merchant_id
),
ref AS (
    SELECT p.merchant_id,
           COUNT(*)      AS refund_count,
           SUM(r.amount) AS refund_amount
    FROM refund r
    JOIN payment p ON p.payment_id = r.payment_id
    WHERE r.status = 'completed'
    GROUP BY p.merchant_id
)
SELECT m.merchant_id,
       m.name AS merchant_name,
       t.name AS tariff_name,
       COALESCE(pay.total_count, 0)    AS total_count,
       COALESCE(pay.success_count, 0)  AS success_count,
       COALESCE(pay.declined_count, 0) AS declined_count,
       ROUND(100.0 * COALESCE(pay.declined_count, 0) / NULLIF(pay.total_count, 0), 1) AS decline_rate,
       COALESCE(pay.turnover, 0)       AS turnover,
       COALESCE(pay.fee_amount, 0)     AS fee_amount,
       COALESCE(ref.refund_count, 0)   AS refund_count,
       COALESCE(ref.refund_amount, 0)  AS refund_amount
FROM merchant m
JOIN tariff t ON t.tariff_id = m.tariff_id
LEFT JOIN pay ON pay.merchant_id = m.merchant_id
LEFT JOIN ref ON ref.merchant_id = m.merchant_id;


-- Повернення з даними платежу і магазину (звіт "Повернення")
CREATE OR REPLACE VIEW v_refund_report AS
SELECT r.refund_id,
       r.created_at,
       r.processed_at,
       r.status,
       r.amount,
       r.reason,
       p.payment_id,
       p.order_ref,
       p.amount AS payment_amount,
       m.merchant_id,
       m.name   AS merchant_name,
       c.email  AS customer_email
FROM refund r
JOIN payment  p ON p.payment_id  = r.payment_id
JOIN merchant m ON m.merchant_id = p.merchant_id
JOIN customer c ON c.customer_id = p.customer_id;