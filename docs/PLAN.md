# Plan: Personal Finance Dashboard

**Status: scaffold / WIP.** The pipeline and Streamlit app run on bundled synthetic sample data only.

This page collects the plan for this project in one place. It combines the original project idea (November 26, 2026) with the feature checklist in the [README](../README.md).

## Goal

A personal finance analytics dashboard that shows both data analytics and fintech skills in one project: import transactions, categorize spending, and chart trends, recurring charges, and budget versus actual. It is easy to explain in an interview and covers data cleaning, SQL-style storage, and visuals, without needing real bank access.

## Features

Status matches the README checklist.

### In the scaffold

- [x] CSV transaction import with a documented column schema
- [x] Rule-based auto-categorization
- [x] SQLite persistence stub
- [x] Monthly income / expense / net trends
- [x] Recurring-charge detection
- [x] Budget vs actual by category
- [x] Streamlit app over sample data

### Still to build

- [ ] Learnable / editable category rules
- [ ] Plaid Sandbox import (optional later path; `src/personal_finance_dashboard/plaid_client.py` is a placeholder)
- [ ] Multi-account net-worth view
- [ ] Export of monthly reports

## Tech stack

- Python, pandas
- SQLite for storage (Postgres was also suggested as an option)
- Streamlit for the front end (Power BI was also suggested as an option)
- Optional later: host on Azure, which ties in with AZ-104 studying

## Data rules

- The public repository uses only sample or synthetic data. Never commit real transactions.
- Bundled sample: `data/sample/transactions.csv` and `data/sample/budget.csv` (made-up merchants).
- Your own CSVs stay local, under gitignored `data/raw/`. Columns: `date,description,amount,account`; income is positive, expenses are negative.
- Plaid Sandbox returns fictional institution data and is the suggested next step for a live demo. Credentials go in a local `.env` (see `.env.example`), never in git.

## How to run

See [README: How to run](../README.md#how-to-run).
