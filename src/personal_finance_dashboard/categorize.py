"""Rule-based auto-categorization for transaction descriptions."""

from __future__ import annotations

import re

import pandas as pd

# Keywords are matched case-insensitively on word boundaries against the description.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Income", ("payroll", "direct deposit", "paycheck", "paychecks", "salary")),
    ("Rent", ("rent", "landlord", "apartment", "apartments")),
    (
        "Groceries",
        (
            "grocery",
            "groceries",
            "grocer",
            "grocers",
            "market",
            "markets",
            "supermarket",
            "supermarkets",
        ),
    ),
    (
        "Dining",
        (
            "cafe",
            "cafes",
            "coffee",
            "diner",
            "diners",
            "restaurant",
            "restaurants",
            "pizza",
            "taco",
            "tacos",
        ),
    ),
    ("Utilities", ("electric", "utility", "utilities", "water", "gas bill", "internet")),
    ("Transport", ("transit", "metro", "fuel", "gas station", "rideshare", "parking")),
    (
        "Subscriptions",
        ("streamflix", "cloudmail", "membership", "memberships", "subscription", "subscriptions"),
    ),
    (
        "Entertainment",
        (
            "cinema",
            "cinemas",
            "theater",
            "theaters",
            "ticket",
            "tickets",
            "bookstore",
            "bookstores",
        ),
    ),
    ("Shopping", ("outlet", "outlets", "hardware", "store", "stores")),
    ("Health", ("pharmacy", "pharmacies", "clinic", "clinics", "dental")),
]


def categorize_description(description: str) -> str:
    """Return a category for a single description, or Other if no rule matches."""
    text = description.lower()
    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if re.search(rf"\b{re.escape(keyword)}\b", text):
                return category
    return "Other"


def add_categories(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the frame with a category column filled in."""
    out = frame.copy()
    out["category"] = out["description"].map(categorize_description)
    return out
