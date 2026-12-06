"""Load and normalize transaction CSVs.

Expected columns: date, description, amount, account.
Amount convention: income is positive, expenses are negative.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

REQUIRED = ("date", "description", "amount", "account")


def load_transactions_csv(path: str | Path) -> pd.DataFrame:
    """Read a transactions CSV and normalize column names and types."""
    frame = pd.read_csv(path)
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    missing = [col for col in REQUIRED if col not in frame.columns]
    if missing:
        raise ValueError(f"CSV {path} is missing required columns: {missing}")
    frame = frame.loc[:, list(REQUIRED)].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    frame["amount"] = pd.to_numeric(frame["amount"], errors="raise")
    for col in ("description", "account"):
        if frame[col].isna().any():
            raise ValueError(f"CSV {path} has missing values in required column '{col}'")
        frame[col] = frame[col].astype(str).str.strip()
        if (frame[col] == "").any():
            raise ValueError(f"CSV {path} has blank values in required column '{col}'")
    return frame.sort_values("date").reset_index(drop=True)
