-- Load-test dataset (Task 5): a realistic volume for the measured scenarios, NOT a migration and NOT the seed.
--
-- Run on a freshly migrated, empty database (make load-up does: migrate -> create-indexes -> this -> ANALYZE):
--   psql -v sellers=200 -v buyers=5000 -v products_per_seller=50 -v orders=60000 -f perf/dataset.sql
-- Reproducible: setseed() fixes random(), the ids are explicit and the sequences are moved past them afterwards.
--
-- Layout the load script (perf/load.js) relies on:
--   users 1..sellers are sellers  seller<N>@load.test, users sellers+1.. are buyers  buyer<N>@load.test;
--   every password is "load-test-password" (one bcrypt hash, cost 12, computed once: hashing 5 200 users would
--   take ~15 min);
--   seller S owns products (S-1)*pps+1 .. S*pps; the last one of each seller is archived (is_active = false);
--   stock is large, so checkout under load never runs out; prices are whole cents, discounts 0-50 %;
--   orders are single-seller, sellers are skewed (seller 1 sells the most), dates spread over the last 365 days.

\set ON_ERROR_STOP on
\if :{?sellers} \else \set sellers 200 \endif
\if :{?buyers} \else \set buyers 5000 \endif
\if :{?products_per_seller} \else \set products_per_seller 50 \endif
\if :{?orders} \else \set orders 60000 \endif

BEGIN;
SELECT setseed(0.2026);

-- 8 top-level categories, 4 children each
INSERT INTO categories (category_id, name, parent_category_id)
SELECT g, 'Category ' || g, NULL FROM generate_series(1, 8) AS g;
INSERT INTO categories (category_id, name, parent_category_id)
SELECT 8 + g, 'Category ' || (8 + g), 1 + (g - 1) / 4 FROM generate_series(1, 32) AS g;

INSERT INTO users (user_id, first_name, last_name, email, hashed_password, phone, registered_at)
SELECT g,
       'Seller', 'N' || g,
       'seller' || g || '@load.test',
       '$2b$12$R0uo2rhuWVBReR1DYLslHes1OKigCjAx1bXGb0MQSLLqtUVZ8r9Mi',
       '+380' || lpad(g::text, 9, '0'),
       now() - interval '400 days'
FROM generate_series(1, :sellers) AS g;

INSERT INTO users (user_id, first_name, last_name, email, hashed_password, phone, registered_at)
SELECT :sellers + g,
       'Buyer', 'N' || g,
       'buyer' || g || '@load.test',
       '$2b$12$R0uo2rhuWVBReR1DYLslHes1OKigCjAx1bXGb0MQSLLqtUVZ8r9Mi',
       '+381' || lpad(g::text, 9, '0'),
       now() - (random() * interval '365 days')
FROM generate_series(1, :buyers) AS g;

INSERT INTO seller_profiles (seller_id, user_id, store_name, contact_info, return_policy, delivery_terms, is_active)
SELECT g, g, 'Store ' || g, 'store' || g || '@load.test', '14 days', 'Nova Poshta, 1-3 days', true
FROM generate_series(1, :sellers) AS g;

INSERT INTO products (product_id, name, description, price, discount, stock_quantity, owner_id, category_id, is_active)
SELECT p,
       'Product ' || p,
       'Description of product ' || p || ': ' || repeat('lorem ipsum ', 1 + (p % 20)),
       round((1 + random() * 499)::numeric, 2),
       (ARRAY[0, 0, 0, 0, 5, 10, 15, 20, 25, 50])[1 + floor(random() * 10)::int],
       1000000,
       1 + (p - 1) / :products_per_seller,
       9 + floor(random() * 32)::int,
       (p % :products_per_seller) <> 0
FROM generate_series(1, :sellers * :products_per_seller) AS p;

-- orders: buyer uniform, seller skewed (power 2), 1-3 lines of that seller's products
CREATE TEMP TABLE gen_orders ON COMMIT DROP AS
SELECT o AS order_id,
       :sellers + 1 + floor(random() * :buyers)::int AS user_id,
       1 + floor(:sellers * power(random(), 2))::int AS seller_id,
       1 + floor(random() * 3)::int AS lines,
       floor(random() * (:products_per_seller - 4))::int AS first_offset,
       random() AS r,
       now() - (power(random(), 1.5) * interval '365 days') AS created_at
FROM generate_series(1, :orders) AS o;

INSERT INTO orders (order_id, user_id, status, transaction_id, paid_at, tracking_number, shipped_at, cancelled_at,
                    created_at, updated_at)
SELECT order_id, user_id, status,
       CASE WHEN status IN ('PAID', 'FULFILLED') THEN 'gen-' || order_id END,
       CASE WHEN status IN ('PAID', 'FULFILLED') THEN created_at + interval '5 minutes' END,
       CASE WHEN status = 'FULFILLED' THEN 'TRK' || order_id END,
       CASE WHEN status = 'FULFILLED' THEN created_at + interval '1 day' END,
       CASE WHEN status = 'CANCELLED' THEN created_at + interval '1 hour' END,
       created_at, created_at
FROM (
    SELECT *, CASE WHEN r < 0.08 THEN 'PENDING_PAYMENT' WHEN r < 0.18 THEN 'CANCELLED'
                   WHEN r < 0.55 THEN 'PAID' ELSE 'FULFILLED' END AS status
    FROM gen_orders
) AS o;

INSERT INTO order_items (order_id, product_id, title, quantity, price_at_purchase, seller_id)
SELECT o.order_id, p.product_id, p.name, 1 + floor(random() * 3)::int,
       round(p.price * (100 - p.discount) / 100, 2), o.seller_id
FROM gen_orders AS o
CROSS JOIN LATERAL generate_series(0, o.lines - 1) AS line
JOIN products AS p ON p.product_id = (o.seller_id - 1) * :products_per_seller + o.first_offset + line + 1;

SELECT setval('categories_category_id_seq', (SELECT max(category_id) FROM categories));
SELECT setval('users_user_id_seq', (SELECT max(user_id) FROM users));
SELECT setval('seller_profiles_seller_id_seq', (SELECT max(seller_id) FROM seller_profiles));
SELECT setval('products_product_id_seq', (SELECT max(product_id) FROM products));
SELECT setval('orders_order_id_seq', (SELECT max(order_id) FROM orders));
COMMIT;

ANALYZE;

SELECT 'categories' AS "table", count(*) AS rows FROM categories
UNION ALL SELECT 'users', count(*) FROM users
UNION ALL SELECT 'seller_profiles', count(*) FROM seller_profiles
UNION ALL SELECT 'products', count(*) FROM products
UNION ALL SELECT 'orders', count(*) FROM orders
UNION ALL SELECT 'order_items', count(*) FROM order_items
UNION ALL SELECT 'sessions', count(*) FROM sessions;
