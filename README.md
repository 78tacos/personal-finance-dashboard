# Personal Finance Dashboard

**Status: active / v1**

Project plan: [docs/PLAN.md](docs/PLAN.md)

A personal finance analytics dashboard and CLI built to showcase data analytics and fintech engineering in one offline-first project: import transaction CSVs, auto-categorize spending with learnable/editable rules persisted in SQLite, track multi-account net worth, visualize interactive Plotly charts in Streamlit, detect recurring charges, compare budget vs. actual, and export monthly reports.

The repository ships with **synthetic** sample data only (`data/sample/`) so it runs immediately with zero bank credentials or API keys.

## Features

- [x] CSV transaction import with validation and documented schema
- [x] Rule-based auto-categorization with word-boundary matching
- [x] Learnable & editable category rules (priority-ordered keyword and regex rules persisted in SQLite)
- [x] SQLite persistence for transactions (with deduplicating upsert), budgets, accounts, and category rules
- [x] Monthly income / expense / net cashflow trends & savings rate
- [x] Multi-account net-worth view (assets vs. liabilities + per-account balance trajectories)
- [x] Recurring-charge detection with monthly and annualized estimates
- [x] Budget vs. actual comparison with over-budget variance highlighting
- [x] Interactive Streamlit + Plotly dashboard with sidebar filters and CSV upload
- [x] Export of monthly reports in Markdown (`.md`), print-friendly HTML (`.html`), and CSV (`.csv`) via UI or CLI
- [x] Optional Plaid Sandbox REST adapter (offline-safe, enabled only when `.env` credentials are provided)

## Tech stack

- Python 3.11+, pandas, SQLite
- Streamlit + Plotly for interactive charts and UI
- pytest, ruff, and GitHub Actions CI

## How to run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run the CLI summary on bundled sample data
python -m personal_finance_dashboard

# Export a monthly report (md, html, csv, or all)
python -m personal_finance_dashboard --export-month 2025-03 --export-format all --export-dir reports

# Launch the interactive Streamlit dashboard
streamlit run src/personal_finance_dashboard/app.py

# Lint and test
ruff check .
pytest
```

## Data sources

- **Bundled sample:** `data/sample/transactions.csv`, `data/sample/budget.csv`, and `data/sample/accounts.csv` are synthetic (made-up merchants such as Northwind Grocery and Streamflix across checking, savings, investment, and credit card accounts). Never commit real account exports to this public repository.
- **Your own CSVs (local only):**
  - Transactions CSV columns: `date,description,amount,account` (income is positive, expenses are negative).
  - Budget CSV columns: `category,year_month,amount`.
  - Accounts CSV columns: `account,account_type,starting_balance` (`account_type` is `asset` or `liability`).
  - Keep real ledgers under gitignored `data/raw/`, or upload them directly in the Streamlit sidebar.
- **Plaid Sandbox (optional):** Copy `.env.example` to `.env` and set `PLAID_CLIENT_ID` and `PLAID_SECRET` (`PLAID_ENV=sandbox`) to pull fictional institution transactions via `PlaidSandboxClient`. Never commit `.env`.

## License

MIT
