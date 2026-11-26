"""Rule-based auto-categorization for transaction descriptions."""

from __future__ import annotations

import re

import pandas as pd

# Keyword fragments are matched case-insensitively against the description.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Income", ("payroll", "direct deposit", "paycheck", "salary")),
    ("Rent", ("rent", "landlord", "apartment")),
    ("Groceries", ("grocery", "grocer", "market", "supermarket")),
    ("Dining", ("cafe", "coffee", "diner", "restaurant", "pizza", "taco")),
    ("Utilities", ("electric", "utility", "water", "gas bill", "internet")),
    ("Transport", ("transit", "metro", "fuel", "gas station", "rideshare", "parking")),
    ("Subscriptions", ("streamflix", "cloudmail", "membership", "subscription")),
    ("Entertainment", ("cinema", "theater", "tickets", "bookstore")),
    ("Shopping", ("outlet", "hardware", "store")),
    ("Health", ("pharmacy", "clinic", "dental")),
]


def categorize_description(description: str) -> str:
    """Return a category for a single description, or Other if no rule matches."""
    text = description.lower()
    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if re.search(rf"\b{re.escape(keyword)}\b", text) or keyword in text:
                return category
    return "Other"


def add_categories(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the frame with a category column filled in."""
    out = frame.copy()
    out["category"] = out["description"].map(categorize_description)
    return out
