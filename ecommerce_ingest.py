import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path('ecommerce.db')
CSV_FILES = {
    'customers': Path('customers.csv'),
    'products': Path('products.csv'),
    'orders': Path('orders.csv'),
    'order_items': Path('order_items.csv'),
    'transactions': Path('transactions.csv'),
}


def recreate_database(db_path: Path) -> sqlite3.Connection:
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def create_tables(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    cur.execute(
        '''CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            city TEXT,
            state TEXT,
            country TEXT,
            signup_date TEXT
        )'''
    )

    cur.execute(
        '''CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT,
            price REAL NOT NULL,
            brand TEXT,
            rating REAL,
            stock_quantity INTEGER
        )'''
    )

    cur.execute(
        '''CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT,
            total_amount REAL,
            payment_method TEXT,
            status TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )'''
    )

    cur.execute(
        '''CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )'''
    )

    cur.execute(
        '''CREATE TABLE transactions (
            transaction_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            payment_method TEXT,
            payment_status TEXT,
            transaction_timestamp TEXT,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )'''
    )

    conn.commit()


def load_csv(conn: sqlite3.Connection, table: str, csv_path: Path) -> None:
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing CSV file: {csv_path}")

    df = pd.read_csv(csv_path)

    # Normalize date/time columns to ISO strings for SQLite
    datetime_cols = {
        'customers': ['signup_date'],
        'orders': ['order_date'],
        'transactions': ['transaction_timestamp'],
    }
    for col in datetime_cols.get(table, []):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%Y-%m-%d %H:%M:%S').fillna('')

    df.to_sql(table, conn, if_exists='append', index=False)


def validate(conn: sqlite3.Connection) -> None:
    print('\n=== Row counts ===')
    for t in ['customers', 'products', 'orders', 'order_items', 'transactions']:
        cnt = conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
        print(f'{t}: {cnt}')

    print('\n=== Order totals vs order_items sum ===')
    q = '''
        SELECT o.order_id,
               ROUND(o.total_amount, 2) AS order_total,
               ROUND(SUM(oi.subtotal), 2) AS items_total,
               CASE WHEN ABS(o.total_amount - SUM(oi.subtotal)) < 0.01 THEN 'OK' ELSE 'MISMATCH' END AS totals_match
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        GROUP BY o.order_id
        ORDER BY o.order_id;
    '''
    for row in conn.execute(q).fetchall():
        print(row)

    print('\n=== Foreign key integrity checks ===')
    # Orders -> Customers
    missing_customers = conn.execute('''
        SELECT o.order_id, o.customer_id
        FROM orders o
        LEFT JOIN customers c ON c.customer_id = o.customer_id
        WHERE c.customer_id IS NULL
    ''').fetchall()
    print(f'Orders with missing customers: {len(missing_customers)}')

    # Order_items -> Orders/Products
    missing_orders = conn.execute('''
        SELECT oi.order_item_id
        FROM order_items oi
        LEFT JOIN orders o ON o.order_id = oi.order_id
        WHERE o.order_id IS NULL
    ''').fetchall()
    print(f'Order items with missing orders: {len(missing_orders)}')

    missing_products = conn.execute('''
        SELECT oi.order_item_id
        FROM order_items oi
        LEFT JOIN products p ON p.product_id = oi.product_id
        WHERE p.product_id IS NULL
    ''').fetchall()
    print(f'Order items with missing products: {len(missing_products)}')

    # Transactions -> Orders
    missing_tx_orders = conn.execute('''
        SELECT t.transaction_id
        FROM transactions t
        LEFT JOIN orders o ON o.order_id = t.order_id
        WHERE o.order_id IS NULL
    ''').fetchall()
    print(f'Transactions with missing orders: {len(missing_tx_orders)}')


def main():
    print('Creating database and tables...')
    conn = recreate_database(DB_PATH)
    try:
        create_tables(conn)
        print('Loading CSV files...')
        for table, path in CSV_FILES.items():
            print(f'- {table} <- {path}')
            load_csv(conn, table, path)
        print('Running validations...')
        validate(conn)
        print('\nDone. Database at:', DB_PATH.resolve())
    finally:
        conn.close()


if __name__ == '__main__':
    main()
