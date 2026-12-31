-- Q01: Repeat Customer Rate (%)
-- BUG: Groups by `customer_id` (unique per order in Olist) instead of `customer_unique_id`.
-- RESULT: Reports 0.00% repeat customers (-100% error).
WITH cust_orders AS (
    SELECT
        customer_id,
        COUNT(order_id) AS order_cnt
    FROM orders
    WHERE order_status = 'delivered'
    GROUP BY customer_id
)
SELECT
    100.0 * SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END) / COUNT(*) AS repeat_customer_rate_pct
FROM cust_orders;


-- Q02: Delivered Payment Revenue ($)
-- BUG: Fan-out join (orders -> order_items -> order_payments).
-- RESULT: Multiplies payment_value by item count on multi-item orders, inflating revenue.
SELECT
    SUM(p.payment_value) AS total_delivered_payments
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN order_payments p ON o.order_id = p.order_id
WHERE o.order_status = 'delivered';


-- Q03: Category Item Revenue ($)
-- BUG: Uses INNER JOIN on `products` and `category_translation`.
-- RESULT: Silently drops revenue from products with NULL or untranslated category names.
SELECT
    SUM(oi.price) AS category_item_revenue
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
JOIN category_translation t ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered';


-- Q04: Total Customers Mapped to Geolocation (Row Count)
-- BUG: Joins `customers` directly to `geolocation` on zip code without deduplicating.
-- RESULT: Many-to-many explosion multiplies customer rows by 100x+.
SELECT
    COUNT(*) AS mapped_customer_rows
FROM customers c
JOIN geolocation g ON c.customer_zip_code_prefix = g.geolocation_zip_code_prefix;


-- Q05: Delivered Gross Revenue (Price + Freight)
-- BUG: Missing `order_status = 'delivered'` filter.
-- RESULT: Includes canceled, unavailable, and unshipped orders in realized revenue.
SELECT
    SUM(oi.price + oi.freight_value) AS gross_revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id;