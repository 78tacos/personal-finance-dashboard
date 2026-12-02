"""Load and normalize transaction CSVs.

Expected columns: date, description, amount, account.
Amount convention: income is positive, expenses are negative.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

REQUIRED = ("date", "description", "amount", "account")


def _as_stripped_text(series: pd.Series) -> pd.Series:
    """Normalize text cells; missing values become empty strings, not the text 'nan'."""
    return series.fillna("").astype(str).str.strip()


def load_transactions_csv(path: str | Path) -> pd.DataFrame:
    """Read a transactions CSV and normalize column names and types."""
    frame = pd.read_csv(path)
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    missing = [col for col in REQUIRED if col not in frame.columns]
    if missing:
        raise ValueError(f"CSV {path} is missing required columns: {missing}")
    frame = frame.loc[:, list(REQUIRED)].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    frame["description"] = _as_stripped_text(frame["description"])
    frame["amount"] = pd.to_numeric(frame["amount"], errors="raise")
    frame["account"] = _as_stripped_text(frame["account"])
    return frame.sort_values("date").reset_index(drop=True)
