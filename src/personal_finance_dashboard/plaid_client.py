"""Placeholder for a future Plaid sandbox integration.

The dashboard is designed to load transactions from CSVs first. A later option
is the public Plaid Sandbox, which returns fake institution data and does not
touch real bank accounts.

Do not put client IDs or secrets in this module. Read them from the environment
(see ``.env.example``) when this stub is implemented.
"""

from __future__ import annotations


def sandbox_status() -> str:
    """Return a human-readable note about the unimplemented Plaid path."""
    return (
        "Plaid sandbox is not wired up yet. Import a transactions CSV, or set "
        "PLAID_CLIENT_ID / PLAID_SECRET in a local .env when this integration is built."
    )
