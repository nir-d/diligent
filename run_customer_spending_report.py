import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path('ecommerce.db')
OUT_DIR = Path('reports')
OUT_FILE = OUT_DIR / 'customer_spending.csv'

SQL = """
SELECT
  c.customer_id,
  c.name AS customer_name,
  COUNT(DISTINCT o.order_id) AS total_orders,
  SUM(oi.quantity) AS total_items,
  ROUND(SUM(oi.subtotal), 2) AS total_spent,
  ROUND(SUM(oi.subtotal) / COUNT(DISTINCT o.order_id), 2) AS avg_order_value,
  MIN(o.order_date) AS first_order_date,
  MAX(o.order_date) AS last_order_date
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p ON p.product_id = oi.product_id
GROUP BY c.customer_id, c.name
ORDER BY total_spent DESC;
"""

def main():
    if not DB_PATH.exists():
        print(f"Error: '{DB_PATH}' not found. Run 'python ecommerce_ingest.py' first.")
        return

    OUT_DIR.mkdir(exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(SQL, conn)

    df.to_csv(OUT_FILE, index=False)
    print(f"Saved report -> {OUT_FILE.resolve()}")

if __name__ == '__main__':
    main()
