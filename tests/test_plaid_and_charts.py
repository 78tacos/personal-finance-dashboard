"""Tests for the Plaid Sandbox adapter and Plotly chart builders."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import pytest

from personal_finance_dashboard.charts import (
    account_balances_chart,
    budget_vs_actual_chart,
    cashflow_chart,
    category_spending_donut,
    monthly_category_trend_chart,
    net_worth_chart,
)
from personal_finance_dashboard.pipeline import run_pipeline
from personal_finance_dashboard.plaid_client import (
    PlaidConfig,
    PlaidSandboxClient,
    load_plaid_config,
    normalize_plaid_transactions,
    sandbox_status,
)


def test_plaid_config_and_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLAID_CLIENT_ID", raising=False)
    monkeypatch.delenv("PLAID_SECRET", raising=False)
    monkeypatch.delenv("PLAID_ENV", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "PLAID_CLIENT_ID=demo_id\nPLAID_SECRET=demo_secret\nPLAID_ENV=sandbox\n",
        encoding="utf-8",
    )
    cfg = load_plaid_config(env_file=env_file)
    assert cfg.is_configured is True
    assert cfg.base_url == "https://sandbox.plaid.com"
    assert "Ready" in sandbox_status(cfg)

    empty_cfg = PlaidConfig(client_id="", secret="")
    assert empty_cfg.is_configured is False
    assert "unconfigured" in sandbox_status(empty_cfg)


def test_normalize_plaid_transactions_inverts_sign_and_skips_pending() -> None:
    payload: dict[str, Any] = {
        "accounts": [
            {"account_id": "acc_1", "name": "Plaid Checking"},
        ],
        "transactions": [
            {
                "account_id": "acc_1",
                "date": "2025-03-01",
                "merchant_name": "Northwind Grocery",
                "amount": 54.25,
                "pending": False,
            },
            {
                "account_id": "acc_1",
                "date": "2025-03-02",
                "name": "Acme Payroll",
                "amount": -2500.0,
                "pending": False,
            },
            {
                "account_id": "acc_1",
                "date": "2025-03-03",
                "name": "Pending Coffee",
                "amount": 5.50,
                "pending": True,
            },
        ],
    }
    frame = normalize_plaid_transactions(payload)
    assert len(frame) == 2
    assert list(frame["description"]) == ["Northwind Grocery", "Acme Payroll"]
    assert list(frame["amount"]) == [-54.25, 2500.0]
    assert list(frame["account"]) == ["plaid_checking", "plaid_checking"]


def test_plaid_sandbox_client_offline_mock() -> None:
    calls: list[str] = []

    def fake_post(url: str, body: dict[str, Any]) -> dict[str, Any]:
        calls.append(url)
        if url.endswith("/sandbox/public_token/create"):
            return {"public_token": "public-sandbox-123"}
        if url.endswith("/item/public_token/exchange"):
            return {"access_token": "access-sandbox-456"}
        if url.endswith("/transactions/get"):
            return {
                "accounts": [{"account_id": "a1", "name": "Checking"}],
                "transactions": [
                    {
                        "account_id": "a1",
                        "date": "2025-03-10",
                        "name": "BLUE HARBOR CAFE",
                        "amount": 12.5,
                        "pending": False,
                    }
                ],
            }
        raise AssertionError(f"Unexpected URL: {url}")

    cfg = PlaidConfig(client_id="cid", secret="sec", env="sandbox")
    client = PlaidSandboxClient(config=cfg, http_post=fake_post)
    df = client.fetch_sandbox_demo_transactions(days=30)

    assert len(calls) == 3
    assert len(df) == 1
    assert df.iloc[0]["amount"] == pytest.approx(-12.5)


def test_plotly_charts_render_for_sample_and_empty_data(tmp_path: Path) -> None:
    result = run_pipeline(db_path=tmp_path / "charts.sqlite")

    figs = [
        cashflow_chart(result.trends),
        category_spending_donut(result.transactions),
        monthly_category_trend_chart(result.transactions),
        budget_vs_actual_chart(result.budget, year_month="2025-02"),
        net_worth_chart(result.net_worth, result.account_balances),
        account_balances_chart(result.account_balances),
    ]
    for fig in figs:
        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1

    # Empty states should return valid figures with annotations and zero traces
    empty_figs = [
        cashflow_chart(pd.DataFrame()),
        category_spending_donut(pd.DataFrame()),
        monthly_category_trend_chart(pd.DataFrame()),
        budget_vs_actual_chart(pd.DataFrame()),
        net_worth_chart(pd.DataFrame()),
        account_balances_chart(pd.DataFrame()),
    ]
    for fig in empty_figs:
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 0
