import os
import sys
import duckdb
import pandas as pd

DATA_DIR = "data"
OUTPUT_DIR = "validation"
os.makedirs(OUTPUT_DIR, exist_ok=True)

TABLES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}

missing = [f for f in TABLES.values() if not os.path.exists(os.path.join(DATA_DIR, f))]
if missing:
    print(f"ERROR: Missing Olist CSV files in ./{DATA_DIR}/:\n  - " + "\n  - ".join(missing))
    sys.exit(1)

con = duckdb.connect(database=":memory:")
for table_name, filename in TABLES.items():
    filepath = os.path.join(DATA_DIR, filename)
    con.execute(f"CREATE TABLE {table_name} AS SELECT * FROM read_csv_auto('{filepath}')")

orders_df = pd.read_csv(os.path.join(DATA_DIR, TABLES["orders"]))
items_df = pd.read_csv(os.path.join(DATA_DIR, TABLES["order_items"]))
payments_df = pd.read_csv(os.path.join(DATA_DIR, TABLES["order_payments"]))
customers_df = pd.read_csv(os.path.join(DATA_DIR, TABLES["customers"]))

delivered_order_ids = set(orders_df.loc[orders_df["order_status"] == "delivered", "order_id"])

audit_log = []


def record_audit(qid, question, error_type, ai_val, audited_val, ground_truth, tol=0.01):
    is_pass = abs(audited_val - ground_truth) <= tol
    diff_pct = ((ai_val - ground_truth) / ground_truth * 100) if ground_truth != 0 else 0.0
    audit_log.append({
        "Query_ID": qid,
        "Business_Question": question,
        "AI_Error_Type": error_type,
        "AI_Output": round(ai_val, 2),
        "Audited_Output": round(audited_val, 2),
        "Pandas_Ground_Truth": round(ground_truth, 2),
        "AI_Error_%": f"{diff_pct:+.2f}%",
        "Audit_Status": "PASS" if is_pass else "FAIL",
    })


# TRAP 1: customer_id vs. customer_unique_id
ai_q01 = con.execute("""
    WITH cust_orders AS (
        SELECT customer_id, COUNT(order_id) AS order_cnt
        FROM orders WHERE order_status = 'delivered' GROUP BY customer_id
    )
    SELECT 100.0 * SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END) / COUNT(*) FROM cust_orders
""").fetchone()[0]

aud_q01 = con.execute("""
    WITH cust_orders AS (
        SELECT c.customer_unique_id, COUNT(o.order_id) AS order_cnt
        FROM orders o JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered' GROUP BY c.customer_unique_id
    )
    SELECT 100.0 * SUM(CASE WHEN order_cnt > 1 THEN 1 ELSE 0 END) / COUNT(*) FROM cust_orders
""").fetchone()[0]

delivered_cust = orders_df[orders_df["order_status"] == "delivered"].merge(
    customers_df[["customer_id", "customer_unique_id"]], on="customer_id"
)
gt_q01 = (delivered_cust.groupby("customer_unique_id")["order_id"].count() > 1).mean() * 100.0
record_audit("Q01", "Repeat Customer Rate (%)", "Wrong Entity Key (customer_id)", ai_q01, aud_q01, gt_q01)


# TRAP 2: Multi-Item + Split-Payment Fan-Out
ai_q02 = con.execute("""
    SELECT SUM(p.payment_value)
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
""").fetchone()[0]

aud_q02 = con.execute("""
    WITH payments_per_order AS (
        SELECT order_id, SUM(payment_value) AS order_payment_total
        FROM order_payments GROUP BY order_id
    )
    SELECT SUM(p.order_payment_total)
    FROM orders o JOIN payments_per_order p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
""").fetchone()[0]

gt_q02 = payments_df.loc[payments_df["order_id"].isin(delivered_order_ids), "payment_value"].sum()
record_audit("Q02", "Delivered Payment Revenue ($)", "Fan-Out Join (Items x Payments)", ai_q02, aud_q02, gt_q02)


# TRAP 3: Silent INNER JOIN Data Loss on Categories
ai_q03 = con.execute("""
    SELECT SUM(oi.price)
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products p ON oi.product_id = p.product_id
    JOIN category_translation t ON p.product_category_name = t.product_category_name
    WHERE o.order_status = 'delivered'
""").fetchone()[0]

aud_q03 = con.execute("""
    SELECT SUM(oi.price)
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    LEFT JOIN products p ON oi.product_id = p.product_id
    LEFT JOIN category_translation t ON p.product_category_name = t.product_category_name
    WHERE o.order_status = 'delivered'
""").fetchone()[0]

gt_q03 = items_df.loc[items_df["order_id"].isin(delivered_order_ids), "price"].sum()
record_audit("Q03", "Category Item Revenue ($)", "Silent INNER JOIN Drop (NULL Categories)", ai_q03, aud_q03, gt_q03)


# TRAP 4: Geolocation Join Explosion
ai_q04 = con.execute("""
    SELECT COUNT(*)
    FROM customers c
    JOIN geolocation g ON c.customer_zip_code_prefix = g.geolocation_zip_code_prefix
""").fetchone()[0]

aud_q04 = con.execute("""
    WITH geo_dedup AS (
        SELECT geolocation_zip_code_prefix, AVG(geolocation_lat) AS avg_lat, AVG(geolocation_lng) AS avg_lng
        FROM geolocation GROUP BY geolocation_zip_code_prefix
    )
    SELECT COUNT(*)
    FROM customers c LEFT JOIN geo_dedup g ON c.customer_zip_code_prefix = g.geolocation_zip_code_prefix
""").fetchone()[0]

gt_q04 = len(customers_df)
record_audit("Q04", "Total Customers Mapped (Rows)", "Many-to-Many Geolocation Explosion", ai_q04, aud_q04, gt_q04, tol=0)


# TRAP 5: Unfiltered Order Statuses
ai_q05 = con.execute("""
    SELECT SUM(oi.price + oi.freight_value)
    FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
""").fetchone()[0]

aud_q05 = con.execute("""
    SELECT SUM(oi.price + oi.freight_value)
    FROM orders o JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
""").fetchone()[0]

delivered_items = items_df[items_df["order_id"].isin(delivered_order_ids)]
gt_q05 = (delivered_items["price"] + delivered_items["freight_value"]).sum()
record_audit("Q05", "Delivered Gross Revenue ($)", "Unfiltered Canceled/Unavailable Orders", ai_q05, aud_q05, gt_q05)


log_df = pd.DataFrame(audit_log)
output_path = os.path.join(OUTPUT_DIR, "olist_validation_log.csv")
log_df.to_csv(output_path, index=False)

print("\n=== OLIST AI-SQL AUDIT SUMMARY ===")
print(log_df.to_string(index=False))
print(f"\nSaved full validation log to: {output_path}")