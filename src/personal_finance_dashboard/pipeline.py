"""End-to-end personal finance pipeline used by the CLI, Streamlit app, and tests."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from personal_finance_dashboard.budget import budget_vs_actual, load_budget_csv
from personal_finance_dashboard.categorize import CategoryRule, add_categories, default_rules
from personal_finance_dashboard.db import (
    connect,
    load_category_rules,
    replace_accounts,
    replace_budgets,
    replace_transactions,
    seed_default_rules_if_empty,
)
from personal_finance_dashboard.ingest import load_transactions_csv
from personal_finance_dashboard.networth import (
    BALANCE_COLUMNS,
    SUMMARY_COLUMNS,
    infer_accounts,
    load_accounts_csv,
    monthly_account_balances,
    net_worth_summary,
)
from personal_finance_dashboard.paths import (
    DEFAULT_DB,
    SAMPLE_ACCOUNTS,
    SAMPLE_BUDGET,
    SAMPLE_TRANSACTIONS,
)
from personal_finance_dashboard.recurrences import find_recurring
from personal_finance_dashboard.trends import monthly_trends


def _empty_accounts() -> pd.DataFrame:
    return pd.DataFrame(columns=["account", "account_type", "starting_balance"])


def _empty_balances() -> pd.DataFrame:
    return pd.DataFrame(columns=BALANCE_COLUMNS)


def _empty_net_worth() -> pd.DataFrame:
    return pd.DataFrame(columns=SUMMARY_COLUMNS)


@dataclass
class PipelineResult:
    """In-memory outputs of a single pipeline run."""

    transactions: pd.DataFrame
    trends: pd.DataFrame
    recurring: pd.DataFrame
    budget: pd.DataFrame
    accounts: pd.DataFrame = field(default_factory=_empty_accounts)
    account_balances: pd.DataFrame = field(default_factory=_empty_balances)
    net_worth: pd.DataFrame = field(default_factory=_empty_net_worth)
    rules: list[CategoryRule] = field(default_factory=default_rules)


def summarize_ledger(
    transactions: pd.DataFrame,
    budgets: pd.DataFrame,
    accounts: pd.DataFrame | None = None,
    rules: Sequence[CategoryRule] | None = None,
) -> PipelineResult:
    """Categorize and summarize an in-memory transactions DataFrame without disk I/O."""
    active_rules = list(rules) if rules is not None else default_rules()
    categorized = add_categories(transactions, rules=active_rules)
    acct_df = (
        accounts.copy()
        if accounts is not None and not accounts.empty
        else infer_accounts(categorized)
    )
    trends = monthly_trends(categorized) if not categorized.empty else pd.DataFrame(
        columns=["year_month", "income", "expenses", "net", "transactions"]
    )
    recurring = find_recurring(categorized)
    budget = budget_vs_actual(categorized, budgets)
    balances = monthly_account_balances(categorized, acct_df)
    nw = net_worth_summary(balances)
    return PipelineResult(
        transactions=categorized,
        trends=trends,
        recurring=recurring,
        budget=budget,
        accounts=acct_df,
        account_balances=balances,
        net_worth=nw,
        rules=active_rules,
    )


def run_pipeline(
    transactions_path: str | Path = SAMPLE_TRANSACTIONS,
    budget_path: str | Path = SAMPLE_BUDGET,
    db_path: str | Path = DEFAULT_DB,
    accounts_path: str | Path | None = SAMPLE_ACCOUNTS,
    rules: Sequence[CategoryRule] | None = None,
    use_db_rules: bool = True,
) -> PipelineResult:
    """Ingest, categorize, persist to SQLite, and summarize a ledger."""
    raw = load_transactions_csv(transactions_path)
    budgets = load_budget_csv(budget_path)
    if accounts_path is not None and Path(accounts_path).is_file():
        accounts = load_accounts_csv(accounts_path)
    else:
        accounts = infer_accounts(raw)

    with closing(connect(db_path)) as conn:
        if rules is not None:
            active_rules = list(rules)
        elif use_db_rules:
            seed_default_rules_if_empty(conn)
            active_rules = load_category_rules(conn)
        else:
            active_rules = default_rules()

        categorized = add_categories(raw, rules=active_rules)
        with conn:
            replace_transactions(conn, categorized)
            replace_budgets(conn, budgets)
            replace_accounts(conn, accounts)

    trends = monthly_trends(categorized) if not categorized.empty else pd.DataFrame(
        columns=["year_month", "income", "expenses", "net", "transactions"]
    )
    recurring = find_recurring(categorized)
    budget = budget_vs_actual(categorized, budgets)
    balances = monthly_account_balances(categorized, accounts)
    nw = net_worth_summary(balances)
    return PipelineResult(
        transactions=categorized,
        trends=trends,
        recurring=recurring,
        budget=budget,
        accounts=accounts,
        account_balances=balances,
        net_worth=nw,
        rules=active_rules,
    )
