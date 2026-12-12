"""Rule-based and learnable auto-categorization for transaction descriptions."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd

# Keywords are matched case-insensitively on word boundaries against the description.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "Income",
        (
            "payroll",
            "payrolls",
            "direct deposit",
            "direct deposits",
            "paycheck",
            "paychecks",
            "salary",
            "salaries",
            "interest",
            "dividend",
            "dividends",
        ),
    ),
    ("Rent", ("rent", "rents", "landlord", "landlords", "apartment", "apartments")),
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
            "coffees",
            "diner",
            "diners",
            "restaurant",
            "restaurants",
            "pizza",
            "pizzas",
            "taco",
            "tacos",
        ),
    ),
    (
        "Utilities",
        ("electric", "utility", "utilities", "water", "gas bill", "gas bills", "internet"),
    ),
    (
        "Transport",
        (
            "transit",
            "metro",
            "metros",
            "fuel",
            "fuels",
            "gas station",
            "gas stations",
            "rideshare",
            "rideshares",
            "parking",
        ),
    ),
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

DEFAULT_PRIORITY = 100
USER_RULE_PRIORITY = 10


@dataclass(frozen=True)
class CategoryRule:
    """A single categorization rule evaluated in ascending priority order."""

    pattern: str
    category: str
    is_regex: bool = False
    priority: int = DEFAULT_PRIORITY
    rule_id: int | None = None

    def matches(self, text: str) -> bool:
        """Return True if this rule matches the given transaction description."""
        if not self.pattern.strip():
            return False
        if self.is_regex:
            return re.search(self.pattern, text, flags=re.IGNORECASE) is not None
        escaped = re.escape(self.pattern.strip())
        return re.search(rf"\b{escaped}\b", text, flags=re.IGNORECASE) is not None


def validate_rule(rule: CategoryRule) -> None:
    """Validate pattern, category, and regex syntax for a CategoryRule."""
    if not rule.pattern or not rule.pattern.strip():
        raise ValueError("Category rule pattern must not be blank.")
    if not rule.category or not rule.category.strip():
        raise ValueError("Category rule category must not be blank.")
    if rule.is_regex:
        try:
            re.compile(rule.pattern, flags=re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"Invalid regex pattern {rule.pattern!r}: {exc}") from exc


def default_rules() -> list[CategoryRule]:
    """Expand built-in CATEGORY_RULES into a list of CategoryRule entries."""
    rules: list[CategoryRule] = []
    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            rules.append(
                CategoryRule(
                    pattern=keyword,
                    category=category,
                    is_regex=False,
                    priority=DEFAULT_PRIORITY,
                )
            )
    return rules


def available_categories(rules: Sequence[CategoryRule] | None = None) -> list[str]:
    """Return sorted unique category names from rules plus Other."""
    source = default_rules() if rules is None else list(rules)
    cats = {rule.category for rule in source}
    cats.add("Other")
    return sorted(cats)


def learn_rule_from_description(
    description: str,
    category: str,
    *,
    priority: int = USER_RULE_PRIORITY,
) -> CategoryRule:
    """Create a high-priority keyword rule learned from a merchant description.

    Strips trailing numeric store/reference tokens (e.g., ``#1234`` or ``042``)
    so the learned rule generalizes across future charges from the same merchant.
    """
    cleaned = re.sub(r"[#*]?\b\d+\b", "", description).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    pattern = cleaned if cleaned else description.strip()
    rule = CategoryRule(
        pattern=pattern.lower(),
        category=category.strip(),
        is_regex=False,
        priority=priority,
    )
    validate_rule(rule)
    return rule


def categorize_description(
    description: str,
    rules: Sequence[CategoryRule] | None = None,
) -> str:
    """Return a category for a single description, or Other if no rule matches."""
    active_rules = default_rules() if rules is None else sorted(rules, key=lambda r: r.priority)
    for rule in active_rules:
        if rule.matches(description):
            return rule.category
    return "Other"


def add_categories(
    frame: pd.DataFrame,
    rules: Sequence[CategoryRule] | None = None,
) -> pd.DataFrame:
    """Return a copy of the frame with a category column filled in."""
    out = frame.copy()
    ordered_rules = default_rules() if rules is None else sorted(rules, key=lambda r: r.priority)
    out["category"] = out["description"].map(
        lambda desc: categorize_description(str(desc), ordered_rules)
    )
    return out
