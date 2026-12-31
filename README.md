# AI-Assisted SQL Analysis & Validation Log (Olist E-Commerce)

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-In--Memory%20OLAP-FFF000?logo=duckdb&logoColor=black)
![Pandas](https://img.shields.io/badge/Pandas-Ground%20Truth%20Audit-150458?logo=pandas&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-Auditing%20%26%20QA-4479A1)

## Executive Summary

LLMs can generate complex SQL in seconds, but their biggest risk in production analytics isn't syntax errors—it's **silent logic errors**. Queries that execute cleanly yet return inflated revenue, dropped rows, or broken entity counts can quietly corrupt executive dashboards and business decisions.

This project demonstrates a repeatable **AI-SQL Audit Framework** applied to the real-world **Brazilian E-Commerce Public Dataset by Olist** (~100,000 commercial orders across 9 relational tables). I prompted an AI assistant for standard business KPIs, manually audited every query, caught **5 critical silent failures**, and built an automated **Python + DuckDB + Pandas** verification harness (`audit_runner.py`) that reconciles audited SQL against independent ground-truth calculations.

---

## Architecture & Audit Workflow

1. **In-Memory Ingestion (`DuckDB`):** Loads raw Olist CSVs directly into an in-memory OLAP engine for fast, zero-setup, reproducible SQL execution.
2. **Side-by-Side Execution:** Runs both the raw, unedited AI-generated SQL and the manually audited SQL for each business question.
3. **Independent Ground-Truth Reconciliation (`Pandas`):** Recomputes every KPI directly from raw Pandas DataFrames to eliminate SQL confirmation bias.
4. **Automated Validation Log:** Compares `AI_Output`, `Audited_Output`, and `Pandas_Ground_Truth` (within a `0.01` tolerance), quantifies the exact `AI_Error_%`, and exports `validation/olist_validation_log.csv`.

---

## AI Validation Log (5 Caught Silent Failures)

*All 5 audited queries reconciled to `PASS` against independent Pandas ground-truth calculations (tolerance `<= 0.01`). Note: Olist monetary values are denominated in Brazilian Reais (BRL).*

| Query ID | Business Question | AI Error Type | AI Output | Audited Output | Ground Truth | AI Error % | Status |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| **Q01** | Repeat Customer Rate (%) | Wrong Entity Key (`customer_id`) | 0.00% | 3.00% | 3.00% | **-100.00%** | PASS |
| **Q02** | Delivered Payment Revenue | Fan-Out Join (`items × payments`) | 19,776,160.44 | 15,422,461.77 | 15,422,461.77 | **+28.23%** | PASS |
| **Q03** | Category Item Revenue | Silent `INNER JOIN` Drop (`NULL` Categories) | 13,045,530.90 | 13,221,498.11 | 13,221,498.11 | **-1.33%** | PASS |
| **Q04** | Total Customers Mapped (Rows) | Many-to-Many Geolocation Explosion | 15,083,455 | 99,441 | 99,441 | **+15,068.25%** | PASS |
| **Q05** | Delivered Gross Revenue | Unfiltered Canceled/Unavailable Orders | 15,843,553.24 | 15,419,773.75 | 15,419,773.75 | **+2.75%** | PASS |

### Key Business Impact Caught
* **Prevented +28.23% (R$4.35M) revenue overstatement** caused by joining multi-item orders directly to split payments without pre-aggregating to `order_id`.
* **Uncovered 3.00% true repeat-buyer retention** after AI grouped by transactional `customer_id` and reported 0.00% repeat customers (-100% error).
* **Eliminated a 152x row explosion** (15.08M vs. 99,441 customers) by deduplicating `geolocation` zip prefixes prior to joining.
* **Recovered R$176K (-1.33%) in silently dropped item sales** from `NULL`/untranslated categories and **removed R$424K (+2.75%)** in canceled/unavailable order volume.

---

## My AI-SQL Audit Protocol

Every AI-generated query in this repository was vetted against four non-negotiable verification rules:

* **Row-Count Reconciliation:** Compare `COUNT(*)` before and after every `JOIN` and `WHERE` clause to immediately flag accidental fan-outs or unintended data drops.
* **Raw Control Totals:** Establish high-level control totals (e.g., total delivered payments, total unique customers) directly on the base tables first. Every downstream aggregation must reconcile within `0.01`.
* **Entity & Grain Verification:** Verify primary keys vs. display/transactional keys (e.g., `customer_unique_id` vs. `customer_id`) and deduplicate lookup tables before joining.
* **Independent Cross-Check:** Validate final SQL outputs against a separate execution path (Pandas) to prevent repeating the same join logic error twice.

---

## Repository Structure

```text
olist-ai-sql-audit/
├── README.md                          # Project overview, Validation Log, and Audit Protocol
├── .gitignore                         # Excludes large raw Kaggle CSVs and Python cache files
├── requirements.txt                   # Python dependencies (duckdb, pandas)
├── data/                              # Place downloaded Olist CSV files here (not committed)
│   └── .gitkeep
├── sql/
│   ├── 01_ai_generated.sql            # Raw, unedited AI-generated queries
│   ├── 02_audited_final.sql           # Manually audited, production-ready queries
│   └── 03_sanity_checks.sql           # Standalone row-count, NULL, and grain checks
└── validation/
    ├── audit_runner.py                # Automated DuckDB vs. Pandas reconciliation harness
    └── olist_validation_log.csv       # Generated audit report with AI_Error_% and PASS/FAIL status
```

---

## How to Run Locally

### 1. Clone the Repository & Install Dependencies
```bash
git clone [https://github.com/Aditya-Raj26/olist-ai-sql-audit.git](https://github.com/Aditya-Raj26/olist-ai-sql-audit.git)
cd olist-ai-sql-audit
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Download the Olist Dataset
Download the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) from Kaggle and unzip the CSV files into the `data/` directory.

Required files in `data/`:
* `olist_orders_dataset.csv`
* `olist_order_items_dataset.csv`
* `olist_order_payments_dataset.csv`
* `olist_customers_dataset.csv`
* `olist_products_dataset.csv`
* `product_category_name_translation.csv`
* `olist_geolocation_dataset.csv`

### 3. Run the Automated Audit Harness
```bash
python validation/audit_runner.py
```

The script prints the side-by-side audit summary in your terminal and saves the full report to `validation/olist_validation_log.csv`.