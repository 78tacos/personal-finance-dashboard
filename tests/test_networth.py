"""Tests for multi-account balance tracking and monthly net-worth calculations."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from personal_finance_dashboard.networth import (
    infer_accounts,
    load_accounts_csv,
    monthly_account_balances,
    net_worth_summary,
)


def test_monthly_account_balances_and_net_worth_summary() -> None:
    accounts = pd.DataFrame(
        [
            {"account": "checking", "account_type": "asset", "starting_balance": 1000.0},
            {"account": "credit_card", "account_type": "liability", "starting_balance": -200.0},
        ]
    )
    txns = pd.DataFrame(
        [
            {
                "date": pd.Timestamp("2025-01-05"),
                "description": "PAYROLL",
                "amount": 2000.0,
                "account": "checking",
            },
            {
                "date": pd.Timestamp("2025-01-10"),
                "description": "DINNER",
                "amount": -100.0,
                "account": "credit_card",
            },
            {
                "date": pd.Timestamp("2025-02-05"),
                "description": "PAYROLL",
                "amount": 2000.0,
                "account": "checking",
            },
        ]
    )

    balances = monthly_account_balances(txns, accounts)
    summary = net_worth_summary(balances)

    assert list(summary["year_month"]) == ["2025-01", "2025-02"]
    # Jan: checking=3000, credit_card=-300 => net_worth=2700
    assert summary.iloc[0]["assets"] == pytest.approx(3000.0)
    assert summary.iloc[0]["liabilities"] == pytest.approx(-300.0)
    assert summary.iloc[0]["net_worth"] == pytest.approx(2700.0)
    assert summary.iloc[0]["mom_change"] == pytest.approx(0.0)
    # Feb: checking=5000, credit_card=-300 => net_worth=4700 (+2000 MoM)
    assert summary.iloc[1]["net_worth"] == pytest.approx(4700.0)
    assert summary.iloc[1]["mom_change"] == pytest.approx(2000.0)


def test_load_accounts_csv_validation(tmp_path: Path) -> None:
    bad_type = tmp_path / "bad_accounts.csv"
    bad_type.write_text(
        "account,account_type,starting_balance\nchecking,unknown,100.0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid account_type"):
        load_accounts_csv(bad_type)

    good = tmp_path / "good_accounts.csv"
    good.write_text(
        "account,account_type,starting_balance\nchecking,asset,500.0\nvisa,liability,-150.0\n",
        encoding="utf-8",
    )
    loaded = load_accounts_csv(good)
    assert len(loaded) == 2


def test_infer_accounts_detects_liability_names_and_handles_empty() -> None:
    empty = pd.DataFrame(columns=["date", "description", "amount", "account"])
    assert infer_accounts(empty).empty
    assert monthly_account_balances(empty).empty
    assert net_worth_summary(monthly_account_balances(empty)).empty

    txns = pd.DataFrame(
        [
            {"account": "checking"},
            {"account": "auto_loan"},
            {"account": "credit_card"},
        ]
    )
    inferred = infer_accounts(txns).set_index("account")["account_type"].to_dict()
    assert inferred == {
        "auto_loan": "liability",
        "checking": "asset",
        "credit_card": "liability",
    }
