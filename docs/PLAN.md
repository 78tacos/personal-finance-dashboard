# Plan: Personal Finance Dashboard

**Status: v1 complete.** All planned core features are implemented and tested on bundled synthetic sample data; Plaid Sandbox is wired as an optional credential-gated path.

This page collects the plan for this project in one place. It combines the original project idea (November 26, 2026) with the feature checklist in the [README](../README.md).

## Goal

A personal finance analytics dashboard that shows both data analytics and fintech skills in one project: import transactions, categorize spending, and chart trends, recurring charges, net worth, and budget versus actual. It is easy to explain in an interview and covers data cleaning, SQLite storage, interactive visuals, and monthly reporting, without needing real bank access.

## Features

Status matches the README checklist.

### Completed

- [x] CSV transaction import with a documented column schema
- [x] Rule-based auto-categorization (word-boundary keyword matching)
- [x] Learnable / editable category rules (priority-ordered keyword & regex rules persisted in SQLite, plus "learn from transaction" in UI)
- [x] SQLite persistence (`transactions` with deduplicating upsert, `budgets`, `accounts`, `category_rules`)
- [x] Monthly income / expense / net trends & savings rate
- [x] Multi-account net-worth view (assets vs. liabilities and per-account ending balances)
- [x] Recurring-charge detection
- [x] Budget vs actual by category with variance highlighting
- [x] Interactive Streamlit + Plotly dashboard with sidebar filters and CSV uploads
- [x] Export of monthly reports (Markdown, HTML, and CSV via Streamlit and CLI)
- [x] Plaid Sandbox REST adapter (`src/personal_finance_dashboard/plaid_client.py`, optional via `.env`)
- [x] GitHub Actions CI (`ruff` + `pytest`)

### Future ideas

- [ ] Optional Postgres backend alongside SQLite
- [ ] Optional Azure Container Apps / App Service deployment (ties in with AZ-104 studying)

## Tech stack

- Python, pandas, SQLite
- Streamlit + Plotly for the interactive front end
- pytest + ruff + GitHub Actions CI

## Data rules

- The public repository uses only sample or synthetic data. Never commit real transactions.
- Bundled sample: `data/sample/transactions.csv`, `data/sample/budget.csv`, and `data/sample/accounts.csv` (made-up merchants and accounts).
- Your own CSVs stay local, under gitignored `data/raw/`. Columns: `date,description,amount,account`; income is positive, expenses are negative.
- Plaid Sandbox returns fictional institution data. Credentials go in a local `.env` (see `.env.example`), never in git.

## How to run

See [README: How to run](../README.md#how-to-run).
