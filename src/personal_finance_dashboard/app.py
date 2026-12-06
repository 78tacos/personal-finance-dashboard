"""Streamlit dashboard for the sample ledger.

Run with:

    streamlit run src/personal_finance_dashboard/app.py
"""

from __future__ import annotations

import streamlit as st

from personal_finance_dashboard.pipeline import run_pipeline
from personal_finance_dashboard.plaid_client import sandbox_status


def main() -> None:
    """Render a minimal dashboard over the bundled synthetic sample data."""
    st.set_page_config(page_title="Personal Finance Dashboard", layout="wide")
    st.title("Personal Finance Dashboard")
    st.caption("Status: scaffold / WIP — showing bundled synthetic sample data, not real accounts.")
    st.info(sandbox_status())

    result = run_pipeline()
    col1, col2, col3 = st.columns(3)
    if result.trends.empty:
        col1.metric("Latest month income", "$0.00")
        col2.metric("Latest month expenses", "$0.00")
        col3.metric("Latest month net", "$0.00")
    else:
        latest = result.trends.iloc[-1]
        col1.metric("Latest month income", f"${latest['income']:,.2f}")
        col2.metric("Latest month expenses", f"${latest['expenses']:,.2f}")
        col3.metric("Latest month net", f"${latest['net']:,.2f}")

    st.subheader("Monthly trends")
    if not result.trends.empty:
        st.bar_chart(result.trends.set_index("year_month")[["income", "expenses"]])

    st.subheader("Recurring charges")
    st.dataframe(result.recurring, use_container_width=True)

    st.subheader("Budget vs actual")
    st.dataframe(result.budget, use_container_width=True)

    st.subheader("Transactions")
    st.dataframe(result.transactions, use_container_width=True)


if __name__ == "__main__":
    main()
