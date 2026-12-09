"""Compare budgeted amounts to actual spending by category and month."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_budget_csv(path: str | Path) -> pd.DataFrame:
    """Load a budget CSV with columns category, year_month, amount."""
    frame = pd.read_csv(path)
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    required = {"category", "year_month", "amount"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"budget CSV missing columns: {sorted(missing)}")
    frame["amount"] = pd.to_numeric(frame["amount"], errors="raise")
    return frame.loc[:, ["category", "year_month", "amount"]]


def budget_vs_actual(transactions: pd.DataFrame, budgets: pd.DataFrame) -> pd.DataFrame:
    """Return actual spending (absolute expenses) vs budget by category and month."""
    expenses = (
        transactions[transactions["amount"] < 0].copy()
        if not transactions.empty
        else pd.DataFrame()
    )
    if expenses.empty:
        actual = pd.DataFrame(columns=["category", "year_month", "actual"])
    else:
        expenses["year_month"] = pd.to_datetime(expenses["date"]).dt.to_period("M").astype(str)
        actual = (
            expenses.groupby(["category", "year_month"], as_index=False)["amount"]
            .sum()
            .rename(columns={"amount": "actual"})
        )
        actual["actual"] = actual["actual"].abs()
    merged = budgets.merge(actual, on=["category", "year_month"], how="outer")
    merged = merged.rename(columns={"amount": "budgeted"})
    merged["budgeted"] = merged["budgeted"].fillna(0.0).astype(float)
    merged["actual"] = merged["actual"].fillna(0.0).astype(float)
    merged["variance"] = merged["budgeted"] - merged["actual"]
    return merged.sort_values(["year_month", "category"]).reset_index(drop=True)
