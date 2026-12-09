"""Tests for learnable/editable category rules and SQLite persistence."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from personal_finance_dashboard.categorize import (
    CategoryRule,
    add_categories,
    categorize_description,
    default_rules,
    learn_rule_from_description,
    validate_rule,
)
from personal_finance_dashboard.db import (
    connect,
    delete_category_rule,
    load_accounts,
    load_budgets,
    load_category_rules,
    load_transactions,
    replace_accounts,
    replace_budgets,
    save_category_rule,
    seed_default_rules_if_empty,
    upsert_transactions,
)
from personal_finance_dashboard.pipeline import run_pipeline


def test_learn_rule_strips_store_numbers_and_overrides_defaults() -> None:
    learned = learn_rule_from_description("BLUE HARBOR CAFE #402", "Work Meals")
    assert learned.pattern == "blue harbor cafe"
    assert learned.category == "Work Meals"
    assert learned.priority == 10

    rules = [learned, *default_rules()]
    assert categorize_description("BLUE HARBOR CAFE #999", rules=rules) == "Work Meals"
    assert categorize_description("OTHER CAFE", rules=rules) == "Dining"


def test_regex_rule_and_validation() -> None:
    regex_rule = CategoryRule(pattern=r"^uber\s+(trip|eats)", category="Transport", is_regex=True)
    validate_rule(regex_rule)
    assert categorize_description("UBER TRIP 8812", rules=[regex_rule]) == "Transport"
    assert categorize_description("LYFT RIDE", rules=[regex_rule]) == "Other"

    with pytest.raises(ValueError, match="Invalid regex"):
        validate_rule(CategoryRule(pattern="[unclosed", category="Other", is_regex=True))

    with pytest.raises(ValueError, match="blank"):
        validate_rule(CategoryRule(pattern="   ", category="Dining"))


def test_sqlite_rules_crud_and_pipeline_uses_persisted_rules(tmp_path: Path) -> None:
    db_path = tmp_path / "finance.sqlite"
    with closing(connect(db_path)) as conn:
        seed_default_rules_if_empty(conn)
        initial_rules = load_category_rules(conn)
        assert len(initial_rules) > 10

        saved = save_category_rule(conn, learn_rule_from_description("FICTIONAL PIZZA", "Treats"))
        assert saved.rule_id is not None

        # Updating same pattern updates category instead of duplicating
        updated = save_category_rule(
            conn, CategoryRule(pattern="fictional pizza", category="Party", priority=5)
        )
        assert updated.rule_id == saved.rule_id

    result = run_pipeline(db_path=db_path, use_db_rules=True)
    pizza_rows = result.transactions[result.transactions["description"] == "FICTIONAL PIZZA"]
    assert not pizza_rows.empty
    assert (pizza_rows["category"] == "Party").all()

    with closing(connect(db_path)) as conn:
        assert delete_category_rule(conn, int(saved.rule_id)) is True
        assert delete_category_rule(conn, int(saved.rule_id)) is False


def test_upsert_transactions_deduplicates_and_budgets_accounts_roundtrip(tmp_path: Path) -> None:
    db_path = tmp_path / "finance.sqlite"
    txns = add_categories(
        pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2025-01-05"),
                    "description": "NORTHWIND GROCERY",
                    "amount": -50.0,
                    "account": "checking",
                },
                {
                    "date": pd.Timestamp("2025-01-06"),
                    "description": "BLUE HARBOR CAFE",
                    "amount": -8.5,
                    "account": "checking",
                },
            ]
        )
    )
    budgets = pd.DataFrame([{"category": "Groceries", "year_month": "2025-01", "amount": 250.0}])
    accounts = pd.DataFrame(
        [{"account": "checking", "account_type": "asset", "starting_balance": 1000.0}]
    )

    with closing(connect(db_path)) as conn:
        assert upsert_transactions(conn, txns) == 2
        assert upsert_transactions(conn, txns) == 0
        loaded_txns = load_transactions(conn)
        assert len(loaded_txns) == 2

        replace_budgets(conn, budgets)
        assert len(load_budgets(conn)) == 1

        replace_accounts(conn, accounts)
        loaded_accts = load_accounts(conn)
        assert list(loaded_accts["account"]) == ["checking"]
