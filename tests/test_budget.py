"""Tests for budget vs actual outer-join behavior."""

from __future__ import annotations

import pandas as pd
import pytest

from personal_finance_dashboard.budget import budget_vs_actual
from personal_finance_dashboard.pipeline import run_pipeline


def test_budget_vs_actual_includes_unbudgeted_categories_and_months() -> None:
    transactions = pd.DataFrame(
        [
            {"date": pd.Timestamp("2025-01-10"), "category": "Groceries", "amount": -100.0},
            {"date": pd.Timestamp("2025-01-15"), "category": "Shopping", "amount": -54.0},
            {"date": pd.Timestamp("2025-02-05"), "category": "Other", "amount": -25.0},
            {"date": pd.Timestamp("2025-01-01"), "category": "Income", "amount": 3000.0},
        ]
    )
    budgets = pd.DataFrame(
        [
            {"category": "Groceries", "year_month": "2025-01", "amount": 250.0},
            {"category": "Dining", "year_month": "2025-01", "amount": 80.0},
        ]
    )

    result = budget_vs_actual(transactions, budgets)
    by_key = {
        (row["category"], row["year_month"]): (row["budgeted"], row["actual"], row["variance"])
        for _, row in result.iterrows()
    }

    assert by_key[("Groceries", "2025-01")] == pytest.approx((250.0, 100.0, 150.0))
    assert by_key[("Dining", "2025-01")] == pytest.approx((80.0, 0.0, 80.0))
    assert by_key[("Shopping", "2025-01")] == pytest.approx((0.0, 54.0, -54.0))
    assert by_key[("Other", "2025-02")] == pytest.approx((0.0, 25.0, -25.0))
    assert ("Income", "2025-01") not in by_key


def test_sample_pipeline_retains_unbudgeted_shopping_expense(tmp_path) -> None:
    result = run_pipeline(db_path=tmp_path / "finance.db")
    shopping = result.budget[
        (result.budget["category"] == "Shopping") & (result.budget["year_month"] == "2025-02")
    ]
    assert len(shopping) == 1
    row = shopping.iloc[0]
    assert row["budgeted"] == pytest.approx(0.0)
    assert row["actual"] == pytest.approx(54.0)
    assert row["variance"] == pytest.approx(-54.0)


def test_budget_vs_actual_handles_no_expenses() -> None:
    transactions = pd.DataFrame(
        [{"date": pd.Timestamp("2025-01-02"), "category": "Income", "amount": 3200.0}]
    )
    budgets = pd.DataFrame([{"category": "Rent", "year_month": "2025-01", "amount": 1400.0}])

    result = budget_vs_actual(transactions, budgets)
    assert len(result) == 1
    row = result.iloc[0]
    assert row["budgeted"] == pytest.approx(1400.0)
    assert row["actual"] == pytest.approx(0.0)
    assert row["variance"] == pytest.approx(1400.0)
