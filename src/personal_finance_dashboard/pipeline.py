"""End-to-end sample pipeline used by the CLI, Streamlit app, and tests."""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from personal_finance_dashboard.budget import budget_vs_actual, load_budget_csv
from personal_finance_dashboard.categorize import add_categories
from personal_finance_dashboard.db import connect, replace_transactions
from personal_finance_dashboard.ingest import load_transactions_csv
from personal_finance_dashboard.paths import DEFAULT_DB, SAMPLE_BUDGET, SAMPLE_TRANSACTIONS
from personal_finance_dashboard.recurrences import find_recurring
from personal_finance_dashboard.trends import monthly_trends


@dataclass
class PipelineResult:
    """In-memory outputs of a single pipeline run."""

    transactions: pd.DataFrame
    trends: pd.DataFrame
    recurring: pd.DataFrame
    budget: pd.DataFrame


def run_pipeline(
    transactions_path: str | Path = SAMPLE_TRANSACTIONS,
    budget_path: str | Path = SAMPLE_BUDGET,
    db_path: str | Path = DEFAULT_DB,
) -> PipelineResult:
    """Ingest, categorize, persist, and summarize a transactions file."""
    raw = load_transactions_csv(transactions_path)
    categorized = add_categories(raw)
    with closing(connect(db_path)) as conn:
        with conn:
            replace_transactions(conn, categorized)
    trends = monthly_trends(categorized)
    recurring = find_recurring(categorized)
    budgets = load_budget_csv(budget_path)
    budget = budget_vs_actual(categorized, budgets)
    return PipelineResult(
        transactions=categorized,
        trends=trends,
        recurring=recurring,
        budget=budget,
    )
