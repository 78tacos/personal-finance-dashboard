"""Command-line entry point that prints a summary of the sample ledger."""

from __future__ import annotations

from personal_finance_dashboard.pipeline import run_pipeline
from personal_finance_dashboard.plaid_client import sandbox_status


def main() -> None:
    """Run the sample pipeline and print monthly trends plus recurring charges."""
    result = run_pipeline()
    print("Personal finance dashboard (scaffold) — synthetic sample data only")
    print(sandbox_status())
    print()
    print("Monthly trends")
    print(result.trends.to_string(index=False))
    print()
    print("Recurring charges")
    print(result.recurring.to_string(index=False) if not result.recurring.empty else "  none")
    print()
    print("Budget vs actual")
    print(result.budget.to_string(index=False))


if __name__ == "__main__":
    main()
