"""Monthly income, expense, and net-cash rollups."""

from __future__ import annotations

import pandas as pd


def monthly_trends(frame: pd.DataFrame) -> pd.DataFrame:
    """Aggregate income, expenses, and net amount by calendar month."""
    work = frame.copy()
    work["year_month"] = work["date"].dt.to_period("M").astype(str)
    work["income"] = work["amount"].clip(lower=0)
    work["expenses"] = work["amount"].clip(upper=0).abs()
    summary = work.groupby("year_month", as_index=False).agg(
        income=("income", "sum"),
        expenses=("expenses", "sum"),
        net=("amount", "sum"),
        transactions=("amount", "size"),
    )
    return summary.sort_values("year_month").reset_index(drop=True)
