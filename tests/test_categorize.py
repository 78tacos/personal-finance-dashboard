"""Tests for word-boundary rule matching in transaction categorization."""

from __future__ import annotations

import pytest

from personal_finance_dashboard.categorize import categorize_description


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("CURRENT ELECTRIC", "Utilities"),
        ("TRENTON MARKET", "Groceries"),
        ("ENTERPRISE CAR RENTAL", "Other"),
        ("FLORENTINE CAFE", "Dining"),
        ("PARENT COMPANY PAYROLL", "Income"),
        ("DIFFERENT HARDWARE", "Shopping"),
        ("PINE STREET LANDLORD RENT", "Rent"),
        ("METRO LANDLORDS LLC", "Rent"),
        ("MONTHLY RENTS COLLECTED", "Rent"),
        ("PARENTS ASSOCIATION", "Other"),
        ("OAKWOOD APARTMENTS", "Rent"),
        ("CORNER GROCERIES", "Groceries"),
        ("LATE NIGHT TACOS", "Dining"),
        ("BRICK OVEN PIZZAS", "Dining"),
        ("ROASTERY COFFEES", "Dining"),
        ("CITY UTILITIES", "Utilities"),
        ("WINTER GAS BILLS", "Utilities"),
        ("HIGHWAY GAS STATIONS", "Transport"),
        ("WEEKEND RIDESHARES", "Transport"),
        ("PACIFIC FUELS", "Transport"),
        ("ACME DIRECT DEPOSITS", "Income"),
        ("EXECUTIVE SALARIES", "Income"),
        ("QUARTERLY DIVIDENDS", "Income"),
        ("ANNUAL SUBSCRIPTIONS", "Subscriptions"),
        ("CONCERT TICKET", "Entertainment"),
        ("DOWNTOWN STORES", "Shopping"),
        ("NEIGHBORHOOD PHARMACIES", "Health"),
    ],
)
def test_word_boundary_matching_avoids_substring_false_positives(
    description: str, expected: str
) -> None:
    assert categorize_description(description) == expected
