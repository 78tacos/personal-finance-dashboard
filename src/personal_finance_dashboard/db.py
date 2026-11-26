"""SQLite helpers for imported transactions and monthly budgets."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    account TEXT NOT NULL,
    category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budgets (
    category TEXT NOT NULL,
    year_month TEXT NOT NULL,
    amount REAL NOT NULL,
    PRIMARY KEY (category, year_month)
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection and ensure the schema exists."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)
    return conn


def replace_transactions(conn: sqlite3.Connection, frame: pd.DataFrame) -> None:
    """Replace the transactions table with the given frame."""
    required = {"date", "description", "amount", "account", "category"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"transactions frame missing columns: {sorted(missing)}")
    conn.execute("DELETE FROM transactions")
    frame.loc[:, list(required)].to_sql("transactions", conn, if_exists="append", index=False)
    conn.commit()


def load_transactions(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return all stored transactions as a DataFrame."""
    return pd.read_sql_query(
        "SELECT date, description, amount, account, category FROM transactions",
        conn,
        parse_dates=["date"],
    )
