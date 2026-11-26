"""Smoke test: the sample ledger categorizes, rolls up, and finds recurrences."""

from personal_finance_dashboard.categorize import categorize_description
from personal_finance_dashboard.pipeline import run_pipeline


def test_sample_pipeline_runs() -> None:
    result = run_pipeline()
    assert len(result.transactions) >= 20
    assert set(result.transactions["category"]) >= {"Income", "Rent", "Groceries", "Subscriptions"}
    assert list(result.trends["year_month"]) == ["2025-01", "2025-02", "2025-03"]
    assert (result.trends["income"] > 0).all()
    recurring_names = set(result.recurring["description"])
    assert "STREAMFLIX MEMBERSHIP" in recurring_names
    assert "PINE STREET LANDLORD RENT" in recurring_names
    assert not result.budget.empty
    assert {"budgeted", "actual", "variance"} <= set(result.budget.columns)


def test_unknown_description_is_other() -> None:
    assert categorize_description("UNRECOGNIZED MERCHANT 123") == "Other"
