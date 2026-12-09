"""Interactive Plotly chart builders for the Personal Finance Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

PALETTE = {
    "income": "#10b981",
    "expenses": "#f43f5e",
    "net": "#2563eb",
    "budget": "#94a3b8",
    "under_budget": "#14b8a6",
    "over_budget": "#ef4444",
    "assets": "#0ea5e9",
    "liabilities": "#f97316",
    "net_worth": "#1d4ed8",
}

CATEGORY_COLORS = [
    "#2563eb",
    "#10b981",
    "#f59e0b",
    "#ef4444",
    "#8b5cf6",
    "#06b6d4",
    "#ec4899",
    "#84cc16",
    "#f97316",
    "#64748b",
]


def _empty_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 14, "color": "#64748b"},
    )
    fig.update_layout(
        xaxis={"visible": False},
        yaxis={"visible": False},
        height=320,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
    )
    return fig


def cashflow_chart(trends: pd.DataFrame) -> go.Figure:
    """Grouped bar chart of monthly income & expenses overlaid with net cashflow line."""
    if trends.empty:
        return _empty_figure("No monthly cashflow data available.")

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Income",
            x=trends["year_month"],
            y=trends["income"],
            marker_color=PALETTE["income"],
            hovertemplate="<b>%{x}</b><br>Income: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Expenses",
            x=trends["year_month"],
            y=trends["expenses"],
            marker_color=PALETTE["expenses"],
            hovertemplate="<b>%{x}</b><br>Expenses: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Net Cashflow",
            x=trends["year_month"],
            y=trends["net"],
            mode="lines+markers",
            line={"color": PALETTE["net"], "width": 3},
            marker={"size": 8},
            hovertemplate="<b>%{x}</b><br>Net: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="group",
        xaxis_title="Month",
        yaxis_title="Amount (USD)",
        yaxis_tickprefix="$",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hovermode="x unified",
        height=380,
        margin={"l": 40, "r": 20, "t": 40, "b": 40},
    )
    return fig


def category_spending_donut(transactions: pd.DataFrame) -> go.Figure:
    """Donut chart showing expense distribution across categories."""
    expenses = (
        transactions[transactions["amount"] < 0].copy()
        if not transactions.empty
        else pd.DataFrame()
    )
    if expenses.empty:
        return _empty_figure("No expenses in selected range.")

    grouped = (
        expenses.groupby("category", as_index=False)["amount"]
        .sum()
        .assign(spent=lambda df: df["amount"].abs())
        .sort_values("spent", ascending=False)
    )
    total = float(grouped["spent"].sum())
    fig = go.Figure(
        data=[
            go.Pie(
                labels=grouped["category"],
                values=grouped["spent"],
                hole=0.52,
                marker={"colors": CATEGORY_COLORS[: len(grouped)]},
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>$%{value:,.2f} (%{percent})<extra></extra>",
            )
        ]
    )
    fig.add_annotation(
        text=f"<b>Total</b><br>${total:,.0f}",
        x=0.5,
        y=0.5,
        font={"size": 15},
        showarrow=False,
    )
    fig.update_layout(
        showlegend=False,
        height=380,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
    )
    return fig


def monthly_category_trend_chart(transactions: pd.DataFrame) -> go.Figure:
    """Stacked bar chart of monthly spending broken down by category."""
    expenses = (
        transactions[transactions["amount"] < 0].copy()
        if not transactions.empty
        else pd.DataFrame()
    )
    if expenses.empty:
        return _empty_figure("No monthly category expenses to display.")

    expenses["year_month"] = expenses["date"].dt.to_period("M").astype(str)
    expenses["spent"] = expenses["amount"].abs()
    pivoted = (
        expenses.pivot_table(
            index="year_month",
            columns="category",
            values="spent",
            aggfunc="sum",
            fill_value=0.0,
        )
        .sort_index()
    )
    # Order categories by total spend descending for clean visual stacking
    ordered_cats = pivoted.sum().sort_values(ascending=False).index.tolist()

    fig = go.Figure()
    for idx, cat in enumerate(ordered_cats):
        fig.add_trace(
            go.Bar(
                name=cat,
                x=pivoted.index.tolist(),
                y=pivoted[cat].tolist(),
                marker_color=CATEGORY_COLORS[idx % len(CATEGORY_COLORS)],
                hovertemplate=f"<b>{cat}</b><br>%{{x}}: $%{{y:,.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        barmode="stack",
        xaxis_title="Month",
        yaxis_title="Expenses (USD)",
        yaxis_tickprefix="$",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hovermode="x unified",
        height=380,
        margin={"l": 40, "r": 20, "t": 40, "b": 40},
    )
    return fig


def budget_vs_actual_chart(budget_df: pd.DataFrame, year_month: str | None = None) -> go.Figure:
    """Horizontal comparison chart of budgeted vs actual spending with over-budget highlighting."""
    if budget_df.empty:
        return _empty_figure("No budget comparison data available.")

    work = budget_df.copy()
    if year_month is not None and "year_month" in work.columns:
        work = work[work["year_month"] == year_month]
    if work.empty:
        return _empty_figure(f"No budget rows for {year_month}.")

    work = work.sort_values("actual", ascending=True)
    actual_colors = [
        PALETTE["over_budget"] if row.actual > row.budgeted else PALETTE["under_budget"]
        for row in work.itertuples(index=False)
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Budgeted",
            y=work["category"],
            x=work["budgeted"],
            orientation="h",
            marker_color=PALETTE["budget"],
            opacity=0.65,
            hovertemplate="<b>%{y}</b><br>Budgeted: $%{x:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Actual",
            y=work["category"],
            x=work["actual"],
            orientation="h",
            marker_color=actual_colors,
            customdata=work["variance"],
            hovertemplate=(
                "<b>%{y}</b><br>Actual: $%{x:,.2f}<br>Variance: $%{customdata:+,.2f}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        barmode="group",
        xaxis_title="Amount (USD)",
        xaxis_tickprefix="$",
        yaxis_title="Category",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        height=max(340, 42 * len(work) + 80),
        margin={"l": 40, "r": 20, "t": 40, "b": 40},
    )
    return fig


def net_worth_chart(
    nw_summary: pd.DataFrame, account_balances: pd.DataFrame | None = None
) -> go.Figure:
    """Interactive chart showing Assets, Liabilities, and Net Worth trajectory by month."""
    if nw_summary.empty:
        return _empty_figure("No account balance data available.")

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Assets",
            x=nw_summary["year_month"],
            y=nw_summary["assets"],
            marker_color=PALETTE["assets"],
            opacity=0.8,
            hovertemplate="<b>%{x}</b><br>Assets: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Liabilities",
            x=nw_summary["year_month"],
            y=nw_summary["liabilities"],
            marker_color=PALETTE["liabilities"],
            opacity=0.85,
            hovertemplate="<b>%{x}</b><br>Liabilities: $%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Net Worth",
            x=nw_summary["year_month"],
            y=nw_summary["net_worth"],
            mode="lines+markers",
            line={"color": PALETTE["net_worth"], "width": 3.5},
            marker={"size": 9},
            customdata=nw_summary["mom_change"],
            hovertemplate=(
                "<b>%{x}</b><br>Net Worth: $%{y:,.2f}"
                "<br>MoM Change: $%{customdata:+,.2f}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        barmode="relative",
        xaxis_title="Month",
        yaxis_title="Balance (USD)",
        yaxis_tickprefix="$",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hovermode="x unified",
        height=400,
        margin={"l": 40, "r": 20, "t": 40, "b": 40},
    )
    return fig


def account_balances_chart(account_balances: pd.DataFrame) -> go.Figure:
    """Line chart tracking each individual account's ending balance over time."""
    if account_balances.empty:
        return _empty_figure("No per-account balance history available.")

    fig = go.Figure()
    accounts = sorted(account_balances["account"].unique())
    for idx, acct in enumerate(accounts):
        subset = account_balances[account_balances["account"] == acct].sort_values("year_month")
        fig.add_trace(
            go.Scatter(
                name=acct,
                x=subset["year_month"],
                y=subset["ending_balance"],
                mode="lines+markers",
                line={"width": 2.5, "color": CATEGORY_COLORS[idx % len(CATEGORY_COLORS)]},
                hovertemplate=f"<b>{acct}</b><br>%{{x}}: $%{{y:,.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        xaxis_title="Month",
        yaxis_title="Ending Balance (USD)",
        yaxis_tickprefix="$",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hovermode="x unified",
        height=360,
        margin={"l": 40, "r": 20, "t": 40, "b": 40},
    )
    return fig
