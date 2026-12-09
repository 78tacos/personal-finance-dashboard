"""Resolve sample data and default database paths."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_TRANSACTIONS = REPO_ROOT / "data" / "sample" / "transactions.csv"
SAMPLE_BUDGET = REPO_ROOT / "data" / "sample" / "budget.csv"
SAMPLE_ACCOUNTS = REPO_ROOT / "data" / "sample" / "accounts.csv"
DEFAULT_DB = REPO_ROOT / "data" / "processed" / "finance.sqlite"
