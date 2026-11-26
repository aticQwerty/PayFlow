-- PayFlow: ролі PostgreSQL і права доступу
-- Запускати від користувача postgres після schema.sql, functions.sql і views.sql.
-- Паролі нижче для локальної розробки, ті самі треба вписати в backend/.env

-- Ролі створюються тільки якщо їх ще немає, тому скрипт можна запускати повторно
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'pf_auth') THEN
        CREATE ROLE pf_auth LOGIN PASSWORD 'auth_pass';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'pf_operator') THEN
        CREATE ROLE pf_operator LOGIN PASSWORD 'operator_pass';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'pf_merchant') THEN
        CREATE ROLE pf_merchant LOGIN PASSWORD 'merchant_pass';
    END IF;
END $$;

-- За замовчуванням ніхто, крім власника, не має доступу до таблиць і функцій
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE payflow TO pf_auth, pf_operator, pf_merchant;
GRANT USAGE ON SCHEMA public TO pf_auth, pf_operator, pf_merchant;


-- pf_auth: тільки для перевірки логіна і пароля
GRANT SELECT ON app_user, operator, merchant TO pf_auth;


-- pf_operator: співробітник PayFlow, бачить усе
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pf_operator;
GRANT INSERT, UPDATE ON tariff, merchant, operator, app_user, customer, card, payout TO pf_operator;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO pf_operator;
GRANT EXECUTE ON FUNCTION
    calc_fee(integer, numeric),
    is_valid_transition(varchar, varchar),
    change_payment_status(bigint, varchar, integer, varchar),
    create_refund(bigint, numeric, varchar, integer),
    process_refund(integer, boolean, integer),
    create_payout(integer, date, date, integer)
TO pf_operator;


-- pf_merchant: магазин, тільки читання своїх даних і запит на повернення.
-- Фільтр "тільки свій магазин" робить бекенд
GRANT SELECT ON tariff, merchant, customer, card, payment, payment_status_history,
                refund, payout, payout_item,
                v_payment_list, v_daily_payments, v_refund_report
TO pf_merchant;
-- з таблиці користувачів магазину видно тільки логін, без хеша пароля
GRANT SELECT (user_id, login, role) ON app_user TO pf_merchant;
-- магазин може змінювати тільки свої контакти
GRANT UPDATE (website, contact_name, phone, email) ON merchant TO pf_merchant;
GRANT EXECUTE ON FUNCTION
    calc_fee(integer, numeric),
    is_valid_transition(varchar, varchar),
    create_refund(bigint, numeric, varchar, integer)
TO pf_merchant;


-- Функції бізнес-логіки виконуються з правами власника (SECURITY DEFINER).
-- Так ролям не треба давати прямий UPDATE на payment і refund:
-- змінити статус або створити повернення можна тільки через ці функції з усіма перевірками
ALTER FUNCTION change_payment_status(bigint, varchar, integer, varchar) SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION create_refund(bigint, numeric, varchar, integer)         SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION process_refund(integer, boolean, integer)                SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION create_payout(integer, date, date, integer)              SECURITY DEFINER SET search_path = public, pg_temp;
