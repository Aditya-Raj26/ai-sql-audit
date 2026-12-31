-- CHECK 1: Entity Grain Check (customer_id vs. customer_unique_id)
SELECT
    COUNT(DISTINCT customer_id) AS distinct_order_customer_ids,
    COUNT(DISTINCT customer_unique_id) AS distinct_real_customers
FROM customers;


-- CHECK 2: Row-Count Reconciliation (Detects Items x Payments Fan-Out)
SELECT
    (SELECT COUNT(*) FROM orders WHERE order_status = 'delivered') AS delivered_orders_rows,
    (SELECT COUNT(*)
     FROM orders o
     JOIN order_items oi ON o.order_id = oi.order_id
     JOIN order_payments p ON o.order_id = p.order_id
     WHERE o.order_status = 'delivered') AS fanned_out_rows;


-- CHECK 3: NULL & Unmapped Category Profiling
SELECT
    COUNT(*) AS total_products,
    SUM(CASE WHEN p.product_category_name IS NULL THEN 1 ELSE 0 END) AS null_categories,
    SUM(CASE WHEN p.product_category_name IS NOT NULL AND t.product_category_name IS NULL THEN 1 ELSE 0 END) AS untranslated_categories
FROM products p
LEFT JOIN category_translation t ON p.product_category_name = t.product_category_name;


-- CHECK 4: Geolocation Duplicate Zip Code Check
SELECT
    COUNT(*) AS total_geo_rows,
    COUNT(DISTINCT geolocation_zip_code_prefix) AS distinct_zip_prefixes
FROM geolocation;


-- CHECK 5: Order Status Distribution
SELECT
    order_status,
    COUNT(*) AS order_count
FROM orders
GROUP BY order_status
ORDER BY order_count DESC;