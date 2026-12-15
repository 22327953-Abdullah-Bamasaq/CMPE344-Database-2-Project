-- =====================================================
-- FILE: Views_Reports.sql   (run AFTER DDL, DML and Stored_Programs)
-- The 7 queries of SQL_Queries.sql as VIEWS, so the web application
-- (Admin -> Reports) can read and display their results through the
-- database connection.
-- security_invoker = true  -> the views respect Row Level Security.
-- Safe to run more than once.
-- =====================================================

-- QUERY 1: Order details with customer and restaurant (INNER JOIN, ORDER BY)
CREATE OR REPLACE VIEW public.report_q1_order_details
WITH (security_invoker = true) AS
SELECT
    o.order_id,
    p.full_name AS customer_name,
    r.restaurant_name,
    o.order_date,
    o.order_status,
    o.delivery_address
FROM public.orders o
INNER JOIN public.customers c ON o.customer_id = c.customer_id
INNER JOIN public.profiles p ON c.profile_id = p.profile_id
INNER JOIN public.restaurants r ON o.restaurant_id = r.restaurant_id
ORDER BY o.order_date DESC;

-- QUERY 2: Restaurant sales statistics (JOIN, GROUP BY, COUNT, SUM, AVG)
CREATE OR REPLACE VIEW public.report_q2_restaurant_sales
WITH (security_invoker = true) AS
WITH order_totals AS (
    SELECT
        o.order_id,
        o.restaurant_id,
        SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM public.orders o
    INNER JOIN public.order_items oi ON o.order_id = oi.order_id
    GROUP BY o.order_id, o.restaurant_id
)
SELECT
    r.restaurant_name,
    COUNT(ot.order_id) AS total_orders,
    COALESCE(SUM(ot.total_amount), 0) AS total_sales,
    ROUND(AVG(ot.total_amount), 2) AS average_order_value
FROM public.restaurants r
LEFT JOIN order_totals ot ON r.restaurant_id = ot.restaurant_id
GROUP BY r.restaurant_id, r.restaurant_name
ORDER BY total_sales DESC;

-- QUERY 3: Best-selling menu items (JOIN, GROUP BY, SUM, ORDER BY)
CREATE OR REPLACE VIEW public.report_q3_best_selling_items
WITH (security_invoker = true) AS
SELECT
    m.item_name,
    SUM(oi.quantity) AS units_sold,
    SUM(oi.quantity * oi.unit_price) AS item_revenue
FROM public.order_items oi
INNER JOIN public.menu_items m ON oi.item_id = m.item_id
GROUP BY m.item_id, m.item_name
ORDER BY units_sold DESC, item_revenue DESC;

-- QUERY 4: Total spending for each customer (JOIN, GROUP BY, SUM)
CREATE OR REPLACE VIEW public.report_q4_customer_spending
WITH (security_invoker = true) AS
SELECT
    p.full_name AS customer_name,
    COUNT(DISTINCT o.order_id) AS number_of_orders,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_spending
FROM public.customers c
INNER JOIN public.profiles p ON c.profile_id = p.profile_id
LEFT JOIN public.orders o ON c.customer_id = o.customer_id
LEFT JOIN public.order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, p.full_name
ORDER BY total_spending DESC;

-- QUERY 5: Restaurant ratings (LEFT JOIN, AVG, COUNT, GROUP BY)
CREATE OR REPLACE VIEW public.report_q5_restaurant_ratings
WITH (security_invoker = true) AS
SELECT
    r.restaurant_name,
    COUNT(rv.review_id) AS number_of_reviews,
    ROUND(AVG(rv.rating), 2) AS average_rating
FROM public.restaurants r
LEFT JOIN public.reviews rv ON r.restaurant_id = rv.restaurant_id
GROUP BY r.restaurant_id, r.restaurant_name
ORDER BY average_rating DESC NULLS LAST;

-- QUERY 6: Orders whose total is above the average order total (Subquery, AVG)
CREATE OR REPLACE VIEW public.report_q6_above_avg_orders
WITH (security_invoker = true) AS
SELECT
    order_totals.order_id,
    order_totals.total_amount
FROM (
    SELECT o.order_id, SUM(oi.quantity * oi.unit_price) AS total_amount
    FROM public.orders o
    INNER JOIN public.order_items oi ON o.order_id = oi.order_id
    GROUP BY o.order_id
) AS order_totals
WHERE order_totals.total_amount > (
    SELECT AVG(t.total_amount)
    FROM (
        SELECT SUM(oi.quantity * oi.unit_price) AS total_amount
        FROM public.orders o
        INNER JOIN public.order_items oi ON o.order_id = oi.order_id
        GROUP BY o.order_id
    ) AS t
)
ORDER BY order_totals.total_amount DESC;

-- QUERY 7: Customers who have never placed an order (NOT EXISTS)
CREATE OR REPLACE VIEW public.report_q7_customers_no_orders
WITH (security_invoker = true) AS
SELECT
    c.customer_id,
    p.full_name AS customer_name,
    p.email
FROM public.customers c
INNER JOIN public.profiles p ON c.profile_id = p.profile_id
WHERE NOT EXISTS (
    SELECT 1 FROM public.orders o WHERE o.customer_id = c.customer_id
)
ORDER BY p.full_name;
