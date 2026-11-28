-- EXPLAIN (ANALYZE, BUFFERS) of the hot statements: the top of pg_stat_statements by total time in the baseline
-- runs (docs/evidence/task5/<label>/run-*/pg-statements.csv). The SQL is what the app sends, as SQLAlchemy renders
-- it, with the bound values written in: buyer 1037 (user 1237) and seller 1 (the busiest, the dataset is skewed).
-- make explain runs it on a freshly restored dataset.
\pset pager off
\timing off

\echo '== rows per table (exact) and the planner''s estimate'
SELECT relname AS "table", n_live_tup AS estimate,
       (xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I', relname), false, true, '')))[1]::text::int AS rows,
       pg_size_pretty(pg_total_relation_size(relid)) AS size
FROM pg_stat_user_tables ORDER BY rows DESC;

\echo '== indexes'
SELECT tablename AS "table", indexname AS index, indexdef FROM pg_indexes WHERE schemaname = 'public' ORDER BY 1, 2;

\echo '== 1. GET /products/ (first page, no filter)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('id', products.product_id, 'name', products.name, 'description', products.description,
  'price', products.price, 'discount', products.discount, 'stock_quantity', products.stock_quantity,
  'owner_id', products.owner_id, 'category_id', products.category_id, 'is_active', products.is_active)
FROM products WHERE products.is_active IS true ORDER BY products.product_id LIMIT 20 OFFSET 0;

\echo '== 2. GET /products/ deep page (offset 9000)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('id', products.product_id, 'name', products.name, 'description', products.description,
  'price', products.price, 'discount', products.discount, 'stock_quantity', products.stock_quantity,
  'owner_id', products.owner_id, 'category_id', products.category_id, 'is_active', products.is_active)
FROM products WHERE products.is_active IS true ORDER BY products.product_id LIMIT 20 OFFSET 9000;

\echo '== 3. GET /products/?category_id=20'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('id', products.product_id, 'name', products.name, 'description', products.description,
  'price', products.price, 'discount', products.discount, 'stock_quantity', products.stock_quantity,
  'owner_id', products.owner_id, 'category_id', products.category_id, 'is_active', products.is_active)
FROM products WHERE products.is_active IS true AND products.category_id = 20
ORDER BY products.product_id LIMIT 20 OFFSET 40;

\echo '== 4. GET /products/?min_price=50&max_price=250'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('id', products.product_id, 'name', products.name, 'description', products.description,
  'price', products.price, 'discount', products.discount, 'stock_quantity', products.stock_quantity,
  'owner_id', products.owner_id, 'category_id', products.category_id, 'is_active', products.is_active)
FROM products WHERE products.is_active IS true AND products.price >= 50 AND products.price <= 250
ORDER BY products.product_id LIMIT 20 OFFSET 0;

\echo '== 5. GET /orders/me (buyer: user 1237)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('id', order_totals.order_id, 'status', order_totals.status,
  'created_at', order_totals.created_at, 'updated_at', order_totals.updated_at,
  'total_amount', order_totals.total_amount, 'items_count', order_totals.items_count)
FROM (SELECT orders.order_id AS order_id, orders.user_id AS user_id, orders.status AS status,
        orders.created_at AS created_at, orders.updated_at AS updated_at,
        coalesce(sum(order_items.price_at_purchase * order_items.quantity), 0) AS total_amount,
        coalesce(sum(order_items.quantity), 0) AS items_count
      FROM orders LEFT OUTER JOIN order_items ON order_items.order_id = orders.order_id
      GROUP BY orders.order_id) AS order_totals
WHERE order_totals.user_id = 1237 ORDER BY order_totals.created_at DESC;

\echo '== 6. GET /orders/stats/statuses (seller 1)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('DRAFT', count(*) FILTER (WHERE orders.status = 'DRAFT'),
  'PENDING_PAYMENT', count(*) FILTER (WHERE orders.status = 'PENDING_PAYMENT'),
  'PAID', count(*) FILTER (WHERE orders.status = 'PAID'),
  'FULFILLED', count(*) FILTER (WHERE orders.status = 'FULFILLED'),
  'CANCELLED', count(*) FILTER (WHERE orders.status = 'CANCELLED'))
FROM orders
WHERE EXISTS (SELECT order_items.order_id FROM order_items
              WHERE order_items.order_id = orders.order_id AND order_items.seller_id = 1);

\echo '== 7. GET /orders/stats/daily-revenue?days=30 (seller 1)'
EXPLAIN (ANALYZE, BUFFERS)
SELECT json_build_object('day', to_char(daily.day, 'YYYY-MM-DD'), 'revenue', daily.revenue, 'orders', daily.orders)
FROM (SELECT date_trunc('day', orders.paid_at) AS day,
        sum(order_items.price_at_purchase * order_items.quantity) AS revenue,
        count(DISTINCT orders.order_id) AS orders
      FROM orders JOIN order_items ON order_items.order_id = orders.order_id
      WHERE orders.paid_at IS NOT NULL AND orders.paid_at >= now() - interval '30 days'
        AND order_items.seller_id = 1
      GROUP BY date_trunc('day', orders.paid_at)) AS daily
ORDER BY daily.day DESC;

\echo '== 8. session check on every signed-in request (by primary key) and its sliding-expiry UPDATE'
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM sessions WHERE session_id = 'no-such-session';
