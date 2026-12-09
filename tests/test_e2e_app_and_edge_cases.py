"""End-to-end Streamlit AppTest and edge-case tests for Personal Finance Dashboard."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from personal_finance_dashboard.budget import load_budget_csv
from personal_finance_dashboard.categorize import CategoryRule
from personal_finance_dashboard.paths import REPO_ROOT
from personal_finance_dashboard.pipeline import PipelineResult, summarize_ledger
from personal_finance_dashboard.plaid_client import PlaidConfig, PlaidSandboxClient
from personal_finance_dashboard.recurrences import COLUMNS as REC_COLUMNS
from personal_finance_dashboard.report import (
    export_monthly_report_csv,
    export_monthly_report_html,
    export_monthly_report_markdown,
)


def test_streamlit_app_end_to_end_and_search_filter() -> None:
    app_path = REPO_ROOT / "src" / "personal_finance_dashboard" / "app.py"
    at = AppTest.from_file(str(app_path)).run(timeout=20)
    assert not at.exception
    assert len(at.metric) >= 5
    # Exercise search box in Transactions tab
    search_boxes = [ti for ti in at.text_input if "Search descriptions" in ti.label]
    assert len(search_boxes) == 1
    search_boxes[0].input("NORTHWIND").run(timeout=20)
    assert not at.exception


def test_plaid_error_paths_and_env_validation() -> None:
    with pytest.raises(ValueError, match="Unsupported PLAID_ENV"):
        _ = PlaidConfig(client_id="id", secret="sec", env="staging").base_url

    unconfigured = PlaidSandboxClient(config=PlaidConfig(client_id="", secret=""))
    with pytest.raises(RuntimeError, match="not configured"):
        unconfigured.create_sandbox_public_token()

    prod_client = PlaidSandboxClient(
        config=PlaidConfig(client_id="id", secret="sec", env="production")
    )
    with pytest.raises(RuntimeError, match="PLAID_ENV=sandbox"):
        prod_client.create_sandbox_public_token()


def test_empty_ledger_report_exports_and_budget_csv_validation(tmp_path: Path) -> None:
    empty = PipelineResult(
        transactions=pd.DataFrame(columns=["date", "description", "amount", "account", "category"]),
        trends=pd.DataFrame(columns=["year_month", "income", "expenses", "net", "transactions"]),
        recurring=pd.DataFrame(columns=REC_COLUMNS),
        budget=pd.DataFrame(columns=["category", "year_month", "budgeted", "actual", "variance"]),
    )
    md = export_monthly_report_markdown(empty)
    assert "N/A" in md
    assert "_No data available._" in md

    html_out = export_monthly_report_html(empty)
    assert "<!DOCTYPE html>" in html_out

    csv_out = export_monthly_report_csv(empty)
    assert "date,description,amount,account,category" in csv_out

    bad_budget = tmp_path / "bad_budget.csv"
    bad_budget.write_text("category,amount\nGroceries,200\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        load_budget_csv(bad_budget)


def test_summarize_ledger_applies_custom_priority_rules() -> None:
    txns = pd.DataFrame(
        [
            {
                "date": pd.Timestamp("2025-01-10"),
                "description": "NORTHWIND GROCERY",
                "amount": -80.0,
                "account": "checking",
            }
        ]
    )
    budgets = pd.DataFrame(columns=["category", "year_month", "amount"])
    custom_rules = [CategoryRule(pattern="northwind", category="Organic Food", priority=1)]
    res = summarize_ledger(txns, budgets, rules=custom_rules)
    assert res.transactions.iloc[0]["category"] == "Organic Food"
