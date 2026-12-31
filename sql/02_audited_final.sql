-- Q01 FIXED: Repeat Customer Rate (%)
-- FIX: Joins `customers` and aggregates at the true person grain (`customer_unique_id`).
WITH cust_orders AS (
    SELECT
        c.customer_unique_id,
        COUNT(o.order_id) AS order_cnt
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    100.0 * SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END) / COUNT(*) AS repeat_customer_rate_pct
FROM cust_orders;


-- Q02 FIXED: Delivered Payment Revenue ($)
-- FIX: Pre-aggregates `order_payments` to the `order_id` grain in a CTE before joining.
WITH payments_per_order AS (
    SELECT
        order_id,
        SUM(payment_value) AS order_payment_total
    FROM order_payments
    GROUP BY order_id
)
SELECT
    SUM(p.order_payment_total) AS total_delivered_payments
FROM orders o
JOIN payments_per_order p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered';


-- Q03 FIXED: Category Item Revenue ($)
-- FIX: Uses LEFT JOIN so items with NULL or missing category translations remain in total revenue.
SELECT
    SUM(oi.price) AS category_item_revenue
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
LEFT JOIN products p ON oi.product_id = p.product_id
LEFT JOIN category_translation t ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered';


-- Q04 FIXED: Total Customers Mapped to Geolocation (Row Count)
-- FIX: Deduplicates `geolocation` to 1 row per zip code prefix before LEFT JOINing.
WITH geo_dedup AS (
    SELECT
        geolocation_zip_code_prefix,
        AVG(geolocation_lat) AS avg_lat,
        AVG(geolocation_lng) AS avg_lng
    FROM geolocation
    GROUP BY geolocation_zip_code_prefix
)
SELECT
    COUNT(*) AS mapped_customer_rows
FROM customers c
LEFT JOIN geo_dedup g ON c.customer_zip_code_prefix = g.geolocation_zip_code_prefix;


-- Q05 FIXED: Delivered Gross Revenue (Price + Freight)
-- FIX: Explicitly filters to `order_status = 'delivered'`.
SELECT
    SUM(oi.price + oi.freight_value) AS gross_revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_status = 'delivered';