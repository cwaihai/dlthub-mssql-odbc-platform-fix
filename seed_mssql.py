"""Seed MS SQL with Jaffle Shop data from the public REST API.

Run after `docker compose up -d --wait` once the MSSQL container is healthy.
Uses pyodbc with FreeTDS driver (already installed via homebrew on Mac).
"""

import requests
import pyodbc

MSSQL_HOST = "localhost"
MSSQL_PORT = 1433
MSSQL_USER = "sa"
MSSQL_PASSWORD = "Richmond1234!"
MSSQL_DB = "jaffle_shop"

BASE_URL = "https://jaffle-shop.dlthub.com/api/v1/"

# FreeTDS driver available on Mac via `brew install freetds`
CONN_STR_MASTER = (
    f"DRIVER={{FreeTDS}};SERVER={MSSQL_HOST};PORT={MSSQL_PORT};"
    f"UID={MSSQL_USER};PWD={MSSQL_PASSWORD};DATABASE=master;TDS_Version=7.4;"
)
CONN_STR_DB = (
    f"DRIVER={{FreeTDS}};SERVER={MSSQL_HOST};PORT={MSSQL_PORT};"
    f"UID={MSSQL_USER};PWD={MSSQL_PASSWORD};DATABASE={MSSQL_DB};TDS_Version=7.4;"
)


def fetch_all(resource: str) -> list[dict]:
    url = f"{BASE_URL}{resource}"
    rows = []
    while url:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        rows.extend(data.get("data", data) if isinstance(data, dict) else data)
        link = resp.headers.get("Link", "")
        next_url = None
        for part in link.split(","):
            part = part.strip()
            if 'rel="next"' in part:
                raw = part.split(";")[0].strip().strip("<>")
                # Link headers may be relative — make absolute
                if raw.startswith("/"):
                    from urllib.parse import urlparse
                    parsed = urlparse(BASE_URL)
                    raw = f"{parsed.scheme}://{parsed.netloc}{raw}"
                next_url = raw
        url = next_url
    return rows


DDL = {
    "customers": """
        CREATE TABLE customers (
            id NVARCHAR(50) PRIMARY KEY,
            name NVARCHAR(255),
            email NVARCHAR(255)
        )""",
    "orders": """
        CREATE TABLE orders (
            id NVARCHAR(50) PRIMARY KEY,
            customer_id NVARCHAR(50),
            status NVARCHAR(50),
            amount FLOAT,
            bank_transfer_id NVARCHAR(100),
            coupon_id NVARCHAR(100),
            credit_card_id NVARCHAR(100),
            gift_card_id NVARCHAR(100)
        )""",
    "items": """
        CREATE TABLE items (
            id NVARCHAR(50) PRIMARY KEY,
            order_id NVARCHAR(50),
            sku NVARCHAR(100)
        )""",
    "products": """
        CREATE TABLE products (
            sku NVARCHAR(100) PRIMARY KEY,
            name NVARCHAR(255),
            description NVARCHAR(MAX),
            price FLOAT,
            type NVARCHAR(100)
        )""",
}

RESOURCES = [
    ("customers", ["id", "name", "email"]),
    ("orders", ["id", "customer_id", "status", "amount", "bank_transfer_id", "coupon_id", "credit_card_id", "gift_card_id"]),
    ("items", ["id", "order_id", "sku"]),
    ("products", ["sku", "name", "description", "price", "type"]),
]


def seed():
    # Create DB
    conn = pyodbc.connect(CONN_STR_MASTER, autocommit=True)
    cur = conn.cursor()
    cur.execute(f"IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = '{MSSQL_DB}') CREATE DATABASE {MSSQL_DB}")
    conn.close()

    conn = pyodbc.connect(CONN_STR_DB)
    cur = conn.cursor()

    for resource, cols in RESOURCES:
        print(f"Fetching {resource}...")
        rows = fetch_all(resource)
        print(f"  → {len(rows)} rows fetched")

        cur.execute(f"IF OBJECT_ID('{resource}', 'U') IS NOT NULL DROP TABLE {resource}")
        cur.execute(DDL[resource])
        conn.commit()

        if not rows:
            continue

        placeholders = ", ".join(["?"] * len(cols))
        col_list = ", ".join(cols)
        values_list = [tuple(row.get(c) for c in cols) for row in rows]
        cur.executemany(f"INSERT INTO {resource} ({col_list}) VALUES ({placeholders})", values_list)
        conn.commit()
        print(f"  ✓ seeded {resource}")

    conn.close()
    print(f"\nDone! Jaffle Shop data loaded into {MSSQL_DB} on {MSSQL_HOST}:{MSSQL_PORT}")


if __name__ == "__main__":
    seed()
