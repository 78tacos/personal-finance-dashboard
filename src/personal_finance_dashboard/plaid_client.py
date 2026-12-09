"""Optional Plaid Sandbox REST adapter for fictional institution transactions.

The dashboard loads transactions from CSVs by default so demos and tests work
100% offline. When ``PLAID_CLIENT_ID`` and ``PLAID_SECRET`` are configured in
the environment (or a local gitignored ``.env`` file), ``PlaidSandboxClient``
can create a sandbox public token, exchange it for an access token, and fetch
synthetic transactions from Plaid's Sandbox API.

Never commit credentials or ``.env`` files.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from personal_finance_dashboard.paths import REPO_ROOT

PLAID_ENV_URLS: dict[str, str] = {
    "sandbox": "https://sandbox.plaid.com",
    "development": "https://development.plaid.com",
    "production": "https://production.plaid.com",
}

DEFAULT_SANDBOX_INSTITUTION = "ins_109508"  # First Platypus Bank (Plaid Sandbox)


@dataclass(frozen=True)
class PlaidConfig:
    """Plaid API configuration loaded from environment variables."""

    client_id: str
    secret: str
    env: str = "sandbox"

    @property
    def base_url(self) -> str:
        env_key = self.env.strip().lower()
        if env_key not in PLAID_ENV_URLS:
            valid = sorted(PLAID_ENV_URLS)
            raise ValueError(f"Unsupported PLAID_ENV {self.env!r}; expected one of {valid}")
        return PLAID_ENV_URLS[env_key]

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id.strip() and self.secret.strip())


def _parse_dotenv(path: Path) -> dict[str, str]:
    """Parse simple KEY=VALUE lines from a local .env file without extra dependencies."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def load_plaid_config(env_file: Path | None = None) -> PlaidConfig:
    """Load Plaid credentials from process env, falling back to a local .env file."""
    dotenv_values = _parse_dotenv(env_file or (REPO_ROOT / ".env"))
    client_id = os.environ.get("PLAID_CLIENT_ID") or dotenv_values.get("PLAID_CLIENT_ID", "")
    secret = os.environ.get("PLAID_SECRET") or dotenv_values.get("PLAID_SECRET", "")
    env = os.environ.get("PLAID_ENV") or dotenv_values.get("PLAID_ENV", "sandbox") or "sandbox"
    return PlaidConfig(client_id=client_id.strip(), secret=secret.strip(), env=env.strip().lower())


def is_configured(config: PlaidConfig | None = None) -> bool:
    """Return True if Plaid credentials are available."""
    cfg = config or load_plaid_config()
    return cfg.is_configured


def sandbox_status(config: PlaidConfig | None = None) -> str:
    """Return a human-readable status message for the Plaid Sandbox integration."""
    cfg = config or load_plaid_config()
    if cfg.is_configured:
        return (
            f"Plaid {cfg.env} credentials detected. Ready to pull fictional sandbox transactions."
        )
    return (
        "Plaid sandbox is optional and currently unconfigured (CSV mode active). "
        "Set PLAID_CLIENT_ID and PLAID_SECRET in a local .env to enable live sandbox sync."
    )


def normalize_plaid_transactions(payload: dict[str, Any]) -> pd.DataFrame:
    """Convert a Plaid /transactions/get JSON payload into the dashboard's ledger schema.

    Plaid reports outflows (expenses) as positive numbers and inflows (income) as
    negative numbers. This normalizer negates ``amount`` so income is positive
    and expenses are negative, matching ``ingest.load_transactions_csv``.
    """
    accounts_by_id: dict[str, str] = {}
    for acct in payload.get("accounts", []):
        acct_id = str(acct.get("account_id", ""))
        name = str(acct.get("name") or acct.get("official_name") or acct_id or "plaid_account")
        accounts_by_id[acct_id] = name.strip().lower().replace(" ", "_")

    rows: list[dict[str, Any]] = []
    for txn in payload.get("transactions", []):
        if txn.get("pending"):
            continue
        raw_date = txn.get("date")
        description = str(txn.get("merchant_name") or txn.get("name") or "").strip()
        if not raw_date or not description:
            continue
        # Plaid convention: positive = debit/expense, negative = credit/income.
        amount = -float(txn["amount"])
        acct_name = accounts_by_id.get(str(txn.get("account_id", "")), "plaid_checking")
        rows.append(
            {
                "date": pd.to_datetime(raw_date),
                "description": description,
                "amount": round(amount, 2),
                "account": acct_name,
            }
        )

    if not rows:
        return pd.DataFrame(columns=["date", "description", "amount", "account"])
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def _default_post_json(url: str, body: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Plaid API error ({exc.code}) on {url}: {detail}") from exc


class PlaidSandboxClient:
    """Lightweight client for Plaid Sandbox transaction imports."""

    def __init__(
        self,
        config: PlaidConfig | None = None,
        *,
        http_post: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
        self.config = config or load_plaid_config()
        self._post = http_post or _default_post_json

    def _ensure_configured(self) -> None:
        if not self.config.is_configured:
            raise RuntimeError(
                "Plaid credentials are not configured. Set PLAID_CLIENT_ID and PLAID_SECRET."
            )

    def _call(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._ensure_configured()
        body = {
            "client_id": self.config.client_id,
            "secret": self.config.secret,
            **payload,
        }
        return self._post(f"{self.config.base_url}{endpoint}", body)

    def create_sandbox_public_token(
        self,
        institution_id: str = DEFAULT_SANDBOX_INSTITUTION,
        initial_products: list[str] | None = None,
    ) -> str:
        """Create a fictional Plaid Sandbox public token."""
        if self.config.env != "sandbox":
            raise RuntimeError(
                "create_sandbox_public_token is only supported when PLAID_ENV=sandbox."
            )
        resp = self._call(
            "/sandbox/public_token/create",
            {
                "institution_id": institution_id,
                "initial_products": initial_products or ["transactions"],
            },
        )
        return str(resp["public_token"])

    def exchange_public_token(self, public_token: str) -> str:
        """Exchange a public token for an access token."""
        resp = self._call("/item/public_token/exchange", {"public_token": public_token})
        return str(resp["access_token"])

    def fetch_transactions(
        self,
        access_token: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> pd.DataFrame:
        """Fetch and normalize transactions for an access token."""
        end = end_date or date.today()
        start = start_date or (end - timedelta(days=90))
        payload = self._call(
            "/transactions/get",
            {
                "access_token": access_token,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
            },
        )
        return normalize_plaid_transactions(payload)

    def fetch_sandbox_demo_transactions(
        self,
        *,
        institution_id: str = DEFAULT_SANDBOX_INSTITUTION,
        days: int = 90,
    ) -> pd.DataFrame:
        """End-to-end Sandbox helper: create token, exchange, and fetch transactions."""
        public_token = self.create_sandbox_public_token(institution_id=institution_id)
        access_token = self.exchange_public_token(public_token)
        end = date.today()
        start = end - timedelta(days=days)
        return self.fetch_transactions(access_token, start_date=start, end_date=end)
