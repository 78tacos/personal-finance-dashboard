"""Multi-account balance tracking and monthly net-worth calculations."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ACCOUNT_COLUMNS = ("account", "account_type", "starting_balance")
VALID_ACCOUNT_TYPES = {"asset", "liability"}
BALANCE_COLUMNS = ["year_month", "account", "account_type", "ending_balance"]
SUMMARY_COLUMNS = ["year_month", "assets", "liabilities", "net_worth", "mom_change"]


def load_accounts_csv(path: str | Path) -> pd.DataFrame:
    """Load an accounts CSV with columns account, account_type, starting_balance."""
    frame = pd.read_csv(path)
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    missing = [col for col in ACCOUNT_COLUMNS if col not in frame.columns]
    if missing:
        raise ValueError(f"accounts CSV {path} is missing required columns: {missing}")
    frame = frame.loc[:, list(ACCOUNT_COLUMNS)].copy()
    if frame["account"].isna().any():
        raise ValueError(f"accounts CSV {path} has missing values in 'account'")
    frame["account"] = frame["account"].astype(str).str.strip()
    if (frame["account"] == "").any():
        raise ValueError(f"accounts CSV {path} has blank values in 'account'")
    if frame["account_type"].isna().any():
        raise ValueError(f"accounts CSV {path} has missing values in 'account_type'")
    frame["account_type"] = frame["account_type"].astype(str).str.strip().str.lower()
    invalid_types = set(frame["account_type"]) - VALID_ACCOUNT_TYPES
    if invalid_types:
        raise ValueError(
            f"accounts CSV {path} has invalid account_type values: {sorted(invalid_types)}"
        )
    frame["starting_balance"] = pd.to_numeric(frame["starting_balance"], errors="raise").astype(
        float
    )
    return frame.drop_duplicates(subset=["account"], keep="last").reset_index(drop=True)


def infer_accounts(transactions: pd.DataFrame) -> pd.DataFrame:
    """Build a default accounts table from unique account names in transactions."""
    if transactions.empty or "account" not in transactions.columns:
        return pd.DataFrame(columns=list(ACCOUNT_COLUMNS))
    accounts = sorted(transactions["account"].dropna().astype(str).unique())
    rows = []
    for acct in accounts:
        lower = acct.lower()
        is_liability = any(k in lower for k in ("credit", "loan", "debt", "mortgage"))
        acct_type = "liability" if is_liability else "asset"
        rows.append({"account": acct, "account_type": acct_type, "starting_balance": 0.0})
    return pd.DataFrame(rows, columns=list(ACCOUNT_COLUMNS))


def monthly_account_balances(
    transactions: pd.DataFrame,
    accounts: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compute end-of-month balance for each account using starting balance + cumulative flows."""
    if transactions.empty:
        return pd.DataFrame(columns=BALANCE_COLUMNS)

    inferred = infer_accounts(transactions)
    if accounts is None or accounts.empty:
        acct_df = inferred
    else:
        acct_df = accounts.copy()
        existing = set(acct_df["account"])
        missing_rows = inferred[~inferred["account"].isin(existing)]
        if not missing_rows.empty:
            acct_df = pd.concat([acct_df, missing_rows], ignore_index=True)

    work = transactions.copy()
    work["year_month"] = work["date"].dt.to_period("M").astype(str)
    months = sorted(work["year_month"].unique())

    monthly_flows = (
        work.groupby(["account", "year_month"], as_index=False)["amount"]
        .sum()
        .set_index(["account", "year_month"])["amount"]
        .to_dict()
    )

    rows: list[dict[str, object]] = []
    for _, acct_row in acct_df.iterrows():
        account = str(acct_row["account"])
        account_type = str(acct_row["account_type"])
        running = float(acct_row["starting_balance"])
        for month in months:
            running += float(monthly_flows.get((account, month), 0.0))
            rows.append(
                {
                    "year_month": month,
                    "account": account,
                    "account_type": account_type,
                    "ending_balance": round(running, 2),
                }
            )

    return pd.DataFrame(rows, columns=BALANCE_COLUMNS).sort_values(
        ["year_month", "account"]
    ).reset_index(drop=True)


def net_worth_summary(account_balances: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly assets, liabilities, net worth, and month-over-month change."""
    if account_balances.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)

    rows: list[dict[str, object]] = []
    for month, group in account_balances.groupby("year_month", sort=True):
        assets = float(group.loc[group["account_type"] == "asset", "ending_balance"].sum())
        liabilities = float(group.loc[group["account_type"] == "liability", "ending_balance"].sum())
        net_worth = round(assets + liabilities, 2)
        rows.append(
            {
                "year_month": str(month),
                "assets": round(assets, 2),
                "liabilities": round(liabilities, 2),
                "net_worth": net_worth,
            }
        )

    summary = pd.DataFrame(rows).sort_values("year_month").reset_index(drop=True)
    summary["mom_change"] = summary["net_worth"].diff().fillna(0.0).round(2)
    return summary.loc[:, SUMMARY_COLUMNS]
