"""Detect likely recurring charges from a transaction history."""

from __future__ import annotations

import pandas as pd


def find_recurring(
    frame: pd.DataFrame,
    *,
    amount_tolerance: float = 0.05,
    min_occurrences: int = 2,
) -> pd.DataFrame:
    """Group similar merchant charges that look monthly and recurring.

    A charge is treated as recurring when the same description appears at least
    ``min_occurrences`` times with amounts within ``amount_tolerance`` of the
    median amount for that description.
    """
    expenses = frame[frame["amount"] < 0].copy()
    if expenses.empty:
        return pd.DataFrame(
            columns=["description", "category", "median_amount", "occurrences", "avg_gap_days"]
        )

    rows: list[dict[str, object]] = []
    for description, group in expenses.groupby("description", sort=False):
        group = group.sort_values("date")
        median_amount = group["amount"].median()
        close = group[abs(group["amount"] - median_amount) <= abs(median_amount) * amount_tolerance]
        if len(close) < min_occurrences:
            continue
        gaps = close["date"].diff().dt.days.dropna()
        rows.append(
            {
                "description": description,
                "category": close["category"].mode().iat[0] if "category" in close else "Other",
                "median_amount": float(median_amount),
                "occurrences": int(len(close)),
                "avg_gap_days": float(gaps.mean()) if not gaps.empty else None,
            }
        )
    return pd.DataFrame(rows)
