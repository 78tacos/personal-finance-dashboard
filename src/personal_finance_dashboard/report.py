"""Monthly financial report generation in Markdown, HTML, and CSV formats."""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from personal_finance_dashboard.pipeline import PipelineResult


@dataclass(frozen=True)
class MonthlyReportSummary:
    """Aggregated metrics and tables for a single calendar month."""

    year_month: str
    income: float
    expenses: float
    net: float
    savings_rate_pct: float
    transaction_count: int
    top_expense_category: str
    top_expense_amount: float
    net_worth: float | None
    category_spending: pd.DataFrame
    budget_table: pd.DataFrame
    recurring_table: pd.DataFrame
    account_balances: pd.DataFrame
    transactions: pd.DataFrame


def available_months(transactions: pd.DataFrame) -> list[str]:
    """Return sorted YYYY-MM strings present in the transactions DataFrame."""
    if transactions.empty:
        return []
    return sorted(transactions["date"].dt.to_period("M").astype(str).unique().tolist())


def build_monthly_report(
    result: PipelineResult,
    year_month: str | None = None,
) -> MonthlyReportSummary:
    """Compute summary metrics and sliced tables for a given month (default: latest)."""
    months = available_months(result.transactions)
    if year_month is None:
        target_month = months[-1] if months else "N/A"
    else:
        target_month = year_month

    if result.transactions.empty or target_month == "N/A":
        month_txns = result.transactions.copy()
    else:
        month_mask = result.transactions["date"].dt.to_period("M").astype(str) == target_month
        month_txns = result.transactions.loc[month_mask].copy()

    income = float(month_txns["amount"].clip(lower=0).sum()) if not month_txns.empty else 0.0
    expenses = (
        float(month_txns["amount"].clip(upper=0).abs().sum()) if not month_txns.empty else 0.0
    )
    net = round(income - expenses, 2)
    savings_rate = round((net / income) * 100.0, 1) if income > 0 else 0.0

    exp_txns = (
        month_txns[month_txns["amount"] < 0].copy() if not month_txns.empty else pd.DataFrame()
    )
    if exp_txns.empty:
        cat_spending = pd.DataFrame(columns=["category", "spent", "share_pct"])
        top_cat = "None"
        top_amt = 0.0
    else:
        cat_spending = (
            exp_txns.groupby("category", as_index=False)["amount"]
            .sum()
            .assign(spent=lambda df: df["amount"].abs().round(2))
            .drop(columns=["amount"])
            .sort_values("spent", ascending=False)
            .reset_index(drop=True)
        )
        total_spent = float(cat_spending["spent"].sum())
        cat_spending["share_pct"] = (
            (cat_spending["spent"] / total_spent * 100.0).round(1) if total_spent > 0 else 0.0
        )
        top_cat = str(cat_spending.iloc[0]["category"])
        top_amt = float(cat_spending.iloc[0]["spent"])

    if not result.budget.empty and "year_month" in result.budget.columns:
        budget_table = result.budget[result.budget["year_month"] == target_month].copy()
    else:
        budget_table = result.budget.copy()

    if not result.account_balances.empty and "year_month" in result.account_balances.columns:
        acct_table = result.account_balances[
            result.account_balances["year_month"] == target_month
        ].copy()
    else:
        acct_table = result.account_balances.copy()

    net_worth_val: float | None = None
    if not result.net_worth.empty and "year_month" in result.net_worth.columns:
        nw_row = result.net_worth[result.net_worth["year_month"] == target_month]
        if not nw_row.empty:
            net_worth_val = float(nw_row.iloc[0]["net_worth"])

    return MonthlyReportSummary(
        year_month=target_month,
        income=round(income, 2),
        expenses=round(expenses, 2),
        net=net,
        savings_rate_pct=savings_rate,
        transaction_count=int(len(month_txns)),
        top_expense_category=top_cat,
        top_expense_amount=round(top_amt, 2),
        net_worth=net_worth_val,
        category_spending=cat_spending,
        budget_table=budget_table,
        recurring_table=result.recurring.copy(),
        account_balances=acct_table,
        transactions=month_txns,
    )


def _df_to_markdown_table(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    if frame.empty:
        return "_No data available._"
    cols = columns or list(frame.columns)
    subset = frame.loc[:, cols]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    lines = [header, sep]
    for row in subset.itertuples(index=False):
        formatted = []
        for val in row:
            if isinstance(val, float):
                formatted.append(f"{val:,.2f}")
            else:
                formatted.append(str(val))
        lines.append("| " + " | ".join(formatted) + " |")
    return "\n".join(lines)


def export_monthly_report_markdown(
    result: PipelineResult,
    year_month: str | None = None,
) -> str:
    """Render a monthly personal finance report as Markdown."""
    summary = build_monthly_report(result, year_month=year_month)
    top_cat_label = f"{summary.top_expense_category} (${summary.top_expense_amount:,.2f})"
    lines = [
        f"# Monthly Finance Report — {summary.year_month}",
        "",
        "## Summary KPIs",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Income | ${summary.income:,.2f} |",
        f"| Expenses | ${summary.expenses:,.2f} |",
        f"| Net Cashflow | ${summary.net:,.2f} |",
        f"| Savings Rate | {summary.savings_rate_pct:.1f}% |",
        f"| Transactions | {summary.transaction_count} |",
        f"| Top Spending Category | {top_cat_label} |",
    ]
    if summary.net_worth is not None:
        lines.append(f"| End-of-Month Net Worth | ${summary.net_worth:,.2f} |")

    lines.extend(
        [
            "",
            "## Spending by Category",
            "",
            _df_to_markdown_table(summary.category_spending, ["category", "spent", "share_pct"]),
            "",
            "## Budget vs. Actual",
            "",
            _df_to_markdown_table(
                summary.budget_table,
                ["category", "budgeted", "actual", "variance"],
            ),
            "",
            "## Account Balances",
            "",
            _df_to_markdown_table(
                summary.account_balances,
                ["account", "account_type", "ending_balance"],
            ),
            "",
            "## Recurring Charges (Full Ledger)",
            "",
            _df_to_markdown_table(
                summary.recurring_table,
                ["description", "category", "median_amount", "occurrences", "avg_gap_days"],
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _df_to_html_table(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    if frame.empty:
        return "<p class='muted'>No data available.</p>"
    cols = columns or list(frame.columns)
    subset = frame.loc[:, cols]
    ths = "".join(f"<th>{html.escape(c.replace('_', ' ').title())}</th>" for c in cols)
    rows_html = []
    for row in subset.itertuples(index=False):
        tds = []
        for val in row:
            if isinstance(val, float):
                tds.append(f"<td class='num'>{val:,.2f}</td>")
            else:
                tds.append(f"<td>{html.escape(str(val))}</td>")
        rows_html.append(f"<tr>{''.join(tds)}</tr>")
    return f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(rows_html)}</tbody></table>"


def export_monthly_report_html(
    result: PipelineResult,
    year_month: str | None = None,
) -> str:
    """Render a self-contained, print-friendly HTML monthly report."""
    summary = build_monthly_report(result, year_month=year_month)
    nw_card = (
        f"<div class='card'><div class='label'>Net Worth</div>"
        f"<div class='val'>${summary.net_worth:,.2f}</div></div>"
        if summary.net_worth is not None
        else ""
    )
    recurring_cols = ["description", "category", "median_amount", "occurrences", "avg_gap_days"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Monthly Finance Report — {html.escape(summary.year_month)}</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    margin: 2rem auto; max-width: 920px; color: #1e293b; line-height: 1.5;
  }}
  h1 {{ border-bottom: 2px solid #0f172a; padding-bottom: 0.4rem; }}
  h2 {{ margin-top: 2rem; color: #0f172a; }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 1rem; margin: 1.25rem 0;
  }}
  .card {{
    background: #f8fafc; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 0.9rem 1rem;
  }}
  .label {{ font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; color: #64748b; }}
  .val {{ font-size: 1.35rem; font-weight: 700; margin-top: 0.25rem; }}
  table {{ border-collapse: collapse; width: 100%; margin-top: 0.5rem; font-size: 0.92rem; }}
  th, td {{ border-bottom: 1px solid #e2e8f0; padding: 0.5rem 0.75rem; text-align: left; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .muted {{ color: #64748b; font-style: italic; }}
</style>
</head>
<body>
  <h1>Monthly Finance Report — {html.escape(summary.year_month)}</h1>
  <div class="grid">
    <div class="card">
      <div class="label">Income</div><div class="val">${summary.income:,.2f}</div>
    </div>
    <div class="card">
      <div class="label">Expenses</div><div class="val">${summary.expenses:,.2f}</div>
    </div>
    <div class="card">
      <div class="label">Net Cashflow</div><div class="val">${summary.net:,.2f}</div>
    </div>
    <div class="card">
      <div class="label">Savings Rate</div><div class="val">{summary.savings_rate_pct:.1f}%</div>
    </div>
    {nw_card}
  </div>

  <h2>Spending by Category</h2>
  {_df_to_html_table(summary.category_spending, ["category", "spent", "share_pct"])}

  <h2>Budget vs. Actual</h2>
  {_df_to_html_table(summary.budget_table, ["category", "budgeted", "actual", "variance"])}

  <h2>Account Balances</h2>
  {_df_to_html_table(summary.account_balances, ["account", "account_type", "ending_balance"])}

  <h2>Recurring Charges</h2>
  {_df_to_html_table(summary.recurring_table, recurring_cols)}
</body>
</html>
"""


def export_monthly_report_csv(
    result: PipelineResult,
    year_month: str | None = None,
) -> str:
    """Export the target month's categorized transactions as CSV text."""
    summary = build_monthly_report(result, year_month=year_month)
    out = summary.transactions.copy()
    if not out.empty and pd.api.types.is_datetime64_any_dtype(out["date"]):
        out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    return out.to_csv(index=False)
