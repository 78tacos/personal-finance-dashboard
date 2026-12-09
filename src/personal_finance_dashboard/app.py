"""Interactive Streamlit dashboard for personal finance analytics.

Run with:

    streamlit run src/personal_finance_dashboard/app.py
"""

from __future__ import annotations

import io
from contextlib import closing
from pathlib import Path

import pandas as pd
import streamlit as st

from personal_finance_dashboard.budget import load_budget_csv
from personal_finance_dashboard.categorize import (
    USER_RULE_PRIORITY,
    CategoryRule,
    available_categories,
    default_rules,
    learn_rule_from_description,
    validate_rule,
)
from personal_finance_dashboard.charts import (
    account_balances_chart,
    budget_vs_actual_chart,
    cashflow_chart,
    category_spending_donut,
    monthly_category_trend_chart,
    net_worth_chart,
)
from personal_finance_dashboard.db import (
    connect,
    delete_category_rule,
    load_category_rules,
    replace_category_rules,
    save_category_rule,
    seed_default_rules_if_empty,
)
from personal_finance_dashboard.ingest import load_transactions_csv
from personal_finance_dashboard.networth import infer_accounts, load_accounts_csv
from personal_finance_dashboard.paths import (
    DEFAULT_DB,
    SAMPLE_ACCOUNTS,
    SAMPLE_BUDGET,
)
from personal_finance_dashboard.pipeline import PipelineResult, run_pipeline, summarize_ledger
from personal_finance_dashboard.plaid_client import (
    PlaidSandboxClient,
    sandbox_status,
)
from personal_finance_dashboard.plaid_client import (
    is_configured as plaid_is_configured,
)
from personal_finance_dashboard.report import (
    available_months,
    export_monthly_report_csv,
    export_monthly_report_html,
    export_monthly_report_markdown,
)


def _read_uploaded_csv(uploaded_file, loader, tmp_name: str) -> pd.DataFrame:
    """Parse a Streamlit UploadedFile using an existing path-based CSV loader."""
    content = uploaded_file.getvalue().decode("utf-8")
    return loader(io.StringIO(content))


def _load_db_rules(db_path: Path = DEFAULT_DB) -> list[CategoryRule]:
    with closing(connect(db_path)) as conn:
        seed_default_rules_if_empty(conn)
        return load_category_rules(conn)


def _filter_result(
    result: PipelineResult,
    *,
    start_date: pd.Timestamp | None,
    end_date: pd.Timestamp | None,
    selected_accounts: list[str],
    selected_categories: list[str],
) -> PipelineResult:
    """Recompute trends, recurrences, and budget slices for active sidebar filters."""
    txns = result.transactions.copy()
    if not txns.empty:
        if start_date is not None:
            txns = txns[txns["date"] >= start_date]
        if end_date is not None:
            txns = txns[txns["date"] <= end_date]
        if selected_accounts:
            txns = txns[txns["account"].isin(selected_accounts)]
        if selected_categories:
            txns = txns[txns["category"].isin(selected_categories)]

    accounts_df = (
        result.accounts[result.accounts["account"].isin(selected_accounts)]
        if selected_accounts and not result.accounts.empty
        else result.accounts
    )

    if not result.budget.empty and "year_month" in result.budget.columns:
        budgets_raw = result.budget.rename(columns={"budgeted": "amount"})[
            ["category", "year_month", "amount"]
        ].copy()
        budgets_raw = budgets_raw[budgets_raw["amount"] > 0]
        if selected_categories:
            budgets_raw = budgets_raw[budgets_raw["category"].isin(selected_categories)]
    else:
        budgets_raw = pd.DataFrame(columns=["category", "year_month", "amount"])

    return summarize_ledger(
        transactions=txns.drop(columns=["category"], errors="ignore"),
        budgets=budgets_raw,
        accounts=accounts_df,
        rules=result.rules,
    )


def _render_kpis(result: PipelineResult) -> None:
    col1, col2, col3, col4, col5 = st.columns(5)
    if result.trends.empty:
        col1.metric("Latest Month Income", "$0.00")
        col2.metric("Latest Month Expenses", "$0.00")
        col3.metric("Latest Month Net", "$0.00")
        col4.metric("Savings Rate", "0.0%")
        col5.metric("Net Worth", "$0.00")
        return

    latest = result.trends.iloc[-1]
    prev = result.trends.iloc[-2] if len(result.trends) >= 2 else None

    income = float(latest["income"])
    expenses = float(latest["expenses"])
    net = float(latest["net"])
    savings_rate = (net / income * 100.0) if income > 0 else 0.0

    inc_delta = f"${income - float(prev['income']):+,.2f}" if prev is not None else None
    exp_delta = f"${expenses - float(prev['expenses']):+,.2f}" if prev is not None else None
    net_delta = f"${net - float(prev['net']):+,.2f}" if prev is not None else None

    col1.metric("Latest Month Income", f"${income:,.2f}", delta=inc_delta)
    col2.metric(
        "Latest Month Expenses",
        f"${expenses:,.2f}",
        delta=exp_delta,
        delta_color="inverse",
    )
    col3.metric("Latest Month Net", f"${net:,.2f}", delta=net_delta)
    col4.metric("Savings Rate", f"{savings_rate:.1f}%")

    if not result.net_worth.empty:
        latest_nw = result.net_worth.iloc[-1]
        nw_delta = (
            f"${float(latest_nw['mom_change']):+,.2f}"
            if len(result.net_worth) >= 2
            else None
        )
        col5.metric("Net Worth", f"${float(latest_nw['net_worth']):,.2f}", delta=nw_delta)
    else:
        col5.metric("Net Worth", "$0.00")


def _render_rules_panel(result: PipelineResult, db_path: Path = DEFAULT_DB) -> None:
    st.subheader("Quick Learn Rule from Transaction")
    if not result.transactions.empty:
        unique_descs = sorted(result.transactions["description"].unique().tolist())
        categories = available_categories(result.rules)
        with st.form("learn_rule_form"):
            c1, c2, c3 = st.columns([3, 2, 1])
            chosen_desc = c1.selectbox("Merchant / Description", options=unique_descs)
            chosen_cat = c2.selectbox("Assign Category", options=categories)
            custom_cat = c3.text_input("Or new category", placeholder="e.g. Travel")
            submitted = st.form_submit_button("Learn & Save Rule")
            if submitted:
                target_cat = custom_cat.strip() or chosen_cat
                try:
                    rule = learn_rule_from_description(chosen_desc, target_cat)
                    with closing(connect(db_path)) as conn:
                        save_category_rule(conn, rule)
                    st.success(f"Saved rule: '{rule.pattern}' -> {rule.category}")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    st.subheader("Category Rules Manager")
    with st.form("add_custom_rule_form"):
        c1, c2, c3, c4 = st.columns([3, 2, 1, 1])
        pattern = c1.text_input("Keyword or Regex Pattern", placeholder="e.g. trader joe")
        category = c2.text_input("Category", placeholder="e.g. Groceries")
        priority = c3.number_input("Priority", min_value=1, max_value=500, value=USER_RULE_PRIORITY)
        is_regex = c4.checkbox("Regex", value=False)
        add_btn = st.form_submit_button("Add / Update Rule")
        if add_btn:
            try:
                new_rule = CategoryRule(
                    pattern=pattern,
                    category=category,
                    is_regex=is_regex,
                    priority=int(priority),
                )
                validate_rule(new_rule)
                with closing(connect(db_path)) as conn:
                    save_category_rule(conn, new_rule)
                st.success(f"Rule saved: '{new_rule.pattern}' -> {new_rule.category}")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    rules_df = pd.DataFrame(
        [
            {
                "id": r.rule_id,
                "priority": r.priority,
                "pattern": r.pattern,
                "category": r.category,
                "is_regex": r.is_regex,
            }
            for r in result.rules
        ]
    )
    st.dataframe(rules_df, width="stretch", hide_index=True)

    c_del, c_reset = st.columns([2, 1])
    custom_ids = [r.rule_id for r in result.rules if r.rule_id is not None]
    if custom_ids:
        del_id = c_del.selectbox(
            "Delete rule by ID",
            options=custom_ids,
            format_func=lambda rid: next(
                (
                    f"#{r.rule_id}: {r.pattern} -> {r.category}"
                    for r in result.rules
                    if r.rule_id == rid
                ),
                str(rid),
            ),
        )
        if c_del.button("Delete Selected Rule"):
            with closing(connect(db_path)) as conn:
                delete_category_rule(conn, int(del_id))
            st.rerun()

    if c_reset.button("Reset to Default Rules"):
        with closing(connect(db_path)) as conn:
            replace_category_rules(conn, default_rules())
        st.rerun()


def main() -> None:
    """Render the interactive Personal Finance Dashboard."""
    st.set_page_config(page_title="Personal Finance Dashboard", layout="wide")
    st.title("Personal Finance Dashboard")
    st.caption(
        "Interactive cashflow, multi-account net worth, budget variance, recurring charges, "
        "and learnable categorization — runs offline on synthetic data by default."
    )

    with st.sidebar:
        st.header("Data Source")
        source_mode = st.radio(
            "Choose ledger source",
            options=["Bundled Sample Data", "Upload CSVs", "Plaid Sandbox"],
            index=0,
        )

        uploaded_txns = None
        uploaded_budget = None
        uploaded_accounts = None
        plaid_fetch = False

        if source_mode == "Upload CSVs":
            uploaded_txns = st.file_uploader("Transactions CSV", type=["csv"])
            uploaded_budget = st.file_uploader("Budget CSV (optional)", type=["csv"])
            uploaded_accounts = st.file_uploader("Accounts CSV (optional)", type=["csv"])
        elif source_mode == "Plaid Sandbox":
            st.info(sandbox_status())
            if plaid_is_configured():
                plaid_fetch = st.button("Sync Plaid Sandbox (90 days)")

    rules = _load_db_rules(DEFAULT_DB)

    if source_mode == "Upload CSVs" and uploaded_txns is not None:
        try:
            raw_txns = _read_uploaded_csv(uploaded_txns, load_transactions_csv, "transactions.csv")
            budgets_df = (
                _read_uploaded_csv(uploaded_budget, load_budget_csv, "budget.csv")
                if uploaded_budget is not None
                else load_budget_csv(SAMPLE_BUDGET)
            )
            accounts_df = (
                _read_uploaded_csv(uploaded_accounts, load_accounts_csv, "accounts.csv")
                if uploaded_accounts is not None
                else infer_accounts(raw_txns)
            )
            base_result = summarize_ledger(
                transactions=raw_txns,
                budgets=budgets_df,
                accounts=accounts_df,
                rules=rules,
            )
        except Exception as exc:
            st.error(f"Could not parse uploaded CSV: {exc}")
            return
    elif source_mode == "Plaid Sandbox" and plaid_fetch:
        try:
            plaid_txns = PlaidSandboxClient().fetch_sandbox_demo_transactions()
            base_result = summarize_ledger(
                transactions=plaid_txns,
                budgets=load_budget_csv(SAMPLE_BUDGET),
                accounts=infer_accounts(plaid_txns),
                rules=rules,
            )
        except Exception as exc:
            st.error(f"Plaid Sandbox sync failed: {exc}")
            base_result = run_pipeline(db_path=DEFAULT_DB)
    else:
        base_result = run_pipeline(
            accounts_path=SAMPLE_ACCOUNTS,
            db_path=DEFAULT_DB,
        )

    with st.sidebar:
        st.divider()
        st.header("Filters")
        if not base_result.transactions.empty:
            min_dt = base_result.transactions["date"].min().date()
            max_dt = base_result.transactions["date"].max().date()
            date_range = st.date_input(
                "Date range", value=(min_dt, max_dt), min_value=min_dt, max_value=max_dt
            )
            if isinstance(date_range, tuple) and len(date_range) == 2:
                start_ts = pd.Timestamp(date_range[0])
                end_ts = pd.Timestamp(date_range[1])
            else:
                start_ts = pd.Timestamp(min_dt)
                end_ts = pd.Timestamp(max_dt)

            all_accounts = sorted(base_result.transactions["account"].unique().tolist())
            selected_accounts = st.multiselect(
                "Accounts", options=all_accounts, default=all_accounts
            )

            all_cats = sorted(base_result.transactions["category"].unique().tolist())
            selected_categories = st.multiselect("Categories", options=all_cats, default=all_cats)
        else:
            start_ts = None
            end_ts = None
            selected_accounts = []
            selected_categories = []

    result = _filter_result(
        base_result,
        start_date=start_ts,
        end_date=end_ts,
        selected_accounts=selected_accounts,
        selected_categories=selected_categories,
    )

    with st.sidebar:
        st.divider()
        st.header("Export Monthly Report")
        months = available_months(result.transactions)
        if months:
            export_month = st.selectbox("Report month", options=months, index=len(months) - 1)
            st.download_button(
                "Download Markdown (.md)",
                data=export_monthly_report_markdown(result, year_month=export_month),
                file_name=f"finance_report_{export_month}.md",
                mime="text/markdown",
            )
            st.download_button(
                "Download HTML (.html)",
                data=export_monthly_report_html(result, year_month=export_month),
                file_name=f"finance_report_{export_month}.html",
                mime="text/html",
            )
            st.download_button(
                "Download CSV (.csv)",
                data=export_monthly_report_csv(result, year_month=export_month),
                file_name=f"finance_report_{export_month}.csv",
                mime="text/csv",
            )
        else:
            st.caption("No transactions available to export.")

    _render_kpis(result)

    tab_overview, tab_budget, tab_networth, tab_recurring, tab_txns = st.tabs(
        [
            "Overview & Cashflow",
            "Budget vs. Actual",
            "Net Worth & Accounts",
            "Recurring Charges",
            "Transactions & Rules",
        ]
    )

    with tab_overview:
        c_left, c_right = st.columns([3, 2])
        with c_left:
            st.subheader("Monthly Income, Expenses & Net Cashflow")
            st.plotly_chart(cashflow_chart(result.trends), width="stretch")
        with c_right:
            st.subheader("Spending Breakdown")
            st.plotly_chart(category_spending_donut(result.transactions), width="stretch")

        st.subheader("Monthly Spending by Category")
        st.plotly_chart(monthly_category_trend_chart(result.transactions), width="stretch")

    with tab_budget:
        st.subheader("Budget vs. Actual Variance")
        budget_months = (
            sorted(result.budget["year_month"].unique().tolist())
            if not result.budget.empty and "year_month" in result.budget.columns
            else []
        )
        if budget_months:
            selected_bmonth = st.selectbox(
                "Select month",
                options=budget_months,
                index=len(budget_months) - 1,
                key="budget_month_select",
            )
            st.plotly_chart(
                budget_vs_actual_chart(result.budget, year_month=selected_bmonth),
                width="stretch",
            )
            month_budget = result.budget[result.budget["year_month"] == selected_bmonth]
            st.dataframe(month_budget, width="stretch", hide_index=True)
        else:
            st.info("No budget data matches the current filters.")

    with tab_networth:
        st.subheader("Net Worth Trajectory (Assets vs. Liabilities)")
        st.plotly_chart(
            net_worth_chart(result.net_worth, result.account_balances),
            width="stretch",
        )
        st.subheader("Account Balances Over Time")
        st.plotly_chart(
            account_balances_chart(result.account_balances),
            width="stretch",
        )
        st.dataframe(result.account_balances, width="stretch", hide_index=True)

    with tab_recurring:
        st.subheader("Detected Recurring Charges")
        if not result.recurring.empty:
            monthly_est = float(result.recurring["median_amount"].abs().sum())
            c1, c2 = st.columns(2)
            c1.metric("Estimated Monthly Recurring", f"${monthly_est:,.2f}")
            c2.metric("Estimated Annualized", f"${monthly_est * 12:,.2f}")
        st.dataframe(result.recurring, width="stretch", hide_index=True)

    with tab_txns:
        st.subheader("Categorized Transactions")
        search = st.text_input("Search descriptions", placeholder="Filter by merchant name...")
        display_txns = result.transactions.copy()
        if search.strip() and not display_txns.empty:
            display_txns = display_txns[
                display_txns["description"].str.contains(search.strip(), case=False, na=False)
            ]
        st.dataframe(display_txns, width="stretch", hide_index=True)
        st.divider()
        _render_rules_panel(base_result, db_path=DEFAULT_DB)


if __name__ == "__main__":
    main()
