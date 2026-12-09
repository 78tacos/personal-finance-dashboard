# Personal Finance Dashboard

**Status: scaffold / WIP**

Project plan: [docs/PLAN.md](docs/PLAN.md)

A starter project for a personal finance analytics dashboard: import transaction CSVs, auto-categorize spending, chart monthly trends, surface recurring charges, and compare budget vs actual. Built to show the overlap between data analytics and fintech without requiring real bank access.

This repository is a scaffold, not a finished product. The pipeline and Streamlit app run on bundled **synthetic** sample data only.

## Planned features

- [x] CSV transaction import with a documented column schema
- [x] Rule-based auto-categorization
- [x] SQLite persistence stub
- [x] Monthly income / expense / net trends
- [x] Recurring-charge detection
- [x] Budget vs actual by category
- [x] Streamlit app over sample data
- [ ] Learnable / editable category rules
- [ ] Plaid Sandbox import (optional later path; see below)
- [ ] Multi-account net-worth view
- [ ] Export of monthly reports

## Tech stack

Python, pandas, SQLite, and Streamlit.

## How to run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m personal_finance_dashboard
streamlit run src/personal_finance_dashboard/app.py
pytest
```

## Data sources

- **Bundled sample:** `data/sample/transactions.csv` and `data/sample/budget.csv` are clearly fake (made-up merchants such as Northwind Grocery and Streamflix). Do not replace them with real account exports in this public repository.
- **Your own CSVs (local only):** use the columns `date,description,amount,account`. Income is positive; expenses are negative. Keep real ledgers out of git (they belong under `data/raw/`, which is gitignored).
- **Plaid Sandbox (later option):** the public Plaid Sandbox returns fictional institution data and is a reasonable next step for a live demo. `src/personal_finance_dashboard/plaid_client.py` is a placeholder. Put credentials in a local `.env` from `.env.example` — never commit secrets.

## License

MIT
