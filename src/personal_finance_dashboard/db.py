"""SQLite helpers for transactions, budgets, category rules, and accounts."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from personal_finance_dashboard.categorize import CategoryRule, default_rules, validate_rule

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

CREATE TABLE IF NOT EXISTS category_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern TEXT NOT NULL,
    category TEXT NOT NULL,
    is_regex INTEGER NOT NULL DEFAULT 0,
    priority INTEGER NOT NULL DEFAULT 100,
    UNIQUE(pattern, is_regex)
);

CREATE TABLE IF NOT EXISTS accounts (
    account TEXT PRIMARY KEY,
    account_type TEXT NOT NULL CHECK(account_type IN ('asset', 'liability')),
    starting_balance REAL NOT NULL DEFAULT 0.0
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection and ensure the schema exists."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)
    return conn


def _normalize_date_column(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    if pd.api.types.is_datetime64_any_dtype(out["date"]):
        out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    else:
        out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    return out


def replace_transactions(conn: sqlite3.Connection, frame: pd.DataFrame) -> None:
    """Replace the transactions table with the given frame."""
    required = ("date", "description", "amount", "account", "category")
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"transactions frame missing columns: {sorted(missing)}")
    conn.execute("DELETE FROM transactions")
    if not frame.empty:
        out = _normalize_date_column(frame.loc[:, list(required)])
        out.to_sql("transactions", conn, if_exists="append", index=False)
    conn.commit()


def upsert_transactions(conn: sqlite3.Connection, frame: pd.DataFrame) -> int:
    """Insert transactions not yet present (matched by date, description, amount, account).

    Returns the number of newly inserted rows.
    """
    required = ("date", "description", "amount", "account", "category")
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"transactions frame missing columns: {sorted(missing)}")
    if frame.empty:
        return 0

    existing = set(
        conn.execute(
            "SELECT date, description, ROUND(amount, 2), account FROM transactions"
        ).fetchall()
    )
    out = _normalize_date_column(frame.loc[:, list(required)])
    new_rows: list[tuple[str, str, float, str, str]] = []
    for row in out.itertuples(index=False):
        key = (str(row.date), str(row.description), round(float(row.amount), 2), str(row.account))
        if key not in existing:
            existing.add(key)
            new_rows.append(
                (
                    str(row.date),
                    str(row.description),
                    float(row.amount),
                    str(row.account),
                    str(row.category),
                )
            )

    if new_rows:
        conn.executemany(
            "INSERT INTO transactions (date, description, amount, account, category) "
            "VALUES (?, ?, ?, ?, ?)",
            new_rows,
        )
        conn.commit()
    return len(new_rows)


def load_transactions(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return all stored transactions as a DataFrame."""
    return pd.read_sql_query(
        "SELECT date, description, amount, account, category FROM transactions ORDER BY date, id",
        conn,
        parse_dates=["date"],
    )


def replace_budgets(conn: sqlite3.Connection, frame: pd.DataFrame) -> None:
    """Replace the budgets table with the given frame."""
    required = ("category", "year_month", "amount")
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"budgets frame missing columns: {sorted(missing)}")
    conn.execute("DELETE FROM budgets")
    if not frame.empty:
        rows = [
            (str(r.category), str(r.year_month), float(r.amount))
            for r in frame.loc[:, list(required)].itertuples(index=False)
        ]
        conn.executemany(
            "INSERT OR REPLACE INTO budgets (category, year_month, amount) VALUES (?, ?, ?)",
            rows,
        )
    conn.commit()


def load_budgets(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return all stored monthly budgets as a DataFrame."""
    return pd.read_sql_query(
        "SELECT category, year_month, amount FROM budgets ORDER BY year_month, category",
        conn,
    )


def replace_accounts(conn: sqlite3.Connection, frame: pd.DataFrame) -> None:
    """Replace the accounts table with the given frame."""
    required = ("account", "account_type", "starting_balance")
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"accounts frame missing columns: {sorted(missing)}")
    conn.execute("DELETE FROM accounts")
    if not frame.empty:
        rows = [
            (str(r.account), str(r.account_type), float(r.starting_balance))
            for r in frame.loc[:, list(required)].itertuples(index=False)
        ]
        conn.executemany(
            "INSERT OR REPLACE INTO accounts (account, account_type, starting_balance) "
            "VALUES (?, ?, ?)",
            rows,
        )
    conn.commit()


def load_accounts(conn: sqlite3.Connection) -> pd.DataFrame:
    """Return all stored accounts as a DataFrame."""
    return pd.read_sql_query(
        "SELECT account, account_type, starting_balance FROM accounts ORDER BY account",
        conn,
    )


def seed_default_rules_if_empty(conn: sqlite3.Connection) -> None:
    """Populate category_rules with built-in defaults if the table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM category_rules").fetchone()[0]
    if count == 0:
        replace_category_rules(conn, default_rules())


def load_category_rules(conn: sqlite3.Connection) -> list[CategoryRule]:
    """Return all persisted category rules ordered by priority then id."""
    rows = conn.execute(
        "SELECT id, pattern, category, is_regex, priority "
        "FROM category_rules ORDER BY priority ASC, id ASC"
    ).fetchall()
    return [
        CategoryRule(
            rule_id=int(row[0]),
            pattern=str(row[1]),
            category=str(row[2]),
            is_regex=bool(row[3]),
            priority=int(row[4]),
        )
        for row in rows
    ]


def save_category_rule(conn: sqlite3.Connection, rule: CategoryRule) -> CategoryRule:
    """Insert or update a category rule keyed on (pattern, is_regex)."""
    validate_rule(rule)
    pattern = rule.pattern.strip()
    category = rule.category.strip()
    is_regex_int = 1 if rule.is_regex else 0
    conn.execute(
        """
        INSERT INTO category_rules (pattern, category, is_regex, priority)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(pattern, is_regex) DO UPDATE SET
            category = excluded.category,
            priority = excluded.priority
        """,
        (pattern, category, is_regex_int, int(rule.priority)),
    )
    conn.commit()
    row = conn.execute(
        "SELECT id FROM category_rules WHERE pattern = ? AND is_regex = ?",
        (pattern, is_regex_int),
    ).fetchone()
    return CategoryRule(
        rule_id=int(row[0]) if row else None,
        pattern=pattern,
        category=category,
        is_regex=rule.is_regex,
        priority=int(rule.priority),
    )


def delete_category_rule(conn: sqlite3.Connection, rule_id: int) -> bool:
    """Delete a category rule by id. Returns True if a row was removed."""
    cur = conn.execute("DELETE FROM category_rules WHERE id = ?", (int(rule_id),))
    conn.commit()
    return cur.rowcount > 0


def replace_category_rules(conn: sqlite3.Connection, rules: Sequence[CategoryRule]) -> None:
    """Replace all persisted category rules with the provided sequence."""
    for rule in rules:
        validate_rule(rule)
    conn.execute("DELETE FROM category_rules")
    conn.executemany(
        "INSERT OR REPLACE INTO category_rules (pattern, category, is_regex, priority) "
        "VALUES (?, ?, ?, ?)",
        [
            (r.pattern.strip(), r.category.strip(), 1 if r.is_regex else 0, int(r.priority))
            for r in rules
        ],
    )
    conn.commit()
