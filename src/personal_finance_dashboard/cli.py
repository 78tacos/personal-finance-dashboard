"""Command-line entry point for running the ledger pipeline and exporting monthly reports."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from personal_finance_dashboard.paths import (
    DEFAULT_DB,
    SAMPLE_ACCOUNTS,
    SAMPLE_BUDGET,
    SAMPLE_TRANSACTIONS,
)
from personal_finance_dashboard.pipeline import run_pipeline
from personal_finance_dashboard.plaid_client import sandbox_status
from personal_finance_dashboard.report import (
    export_monthly_report_csv,
    export_monthly_report_html,
    export_monthly_report_markdown,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="personal-finance-dashboard",
        description="Analyze personal finance CSVs, compute net worth, and export monthly reports.",
    )
    parser.add_argument(
        "--transactions",
        type=Path,
        default=SAMPLE_TRANSACTIONS,
        help="Path to transactions CSV (default: bundled sample).",
    )
    parser.add_argument(
        "--budget",
        type=Path,
        default=SAMPLE_BUDGET,
        help="Path to monthly budget CSV (default: bundled sample).",
    )
    parser.add_argument(
        "--accounts",
        type=Path,
        default=SAMPLE_ACCOUNTS,
        help="Path to accounts CSV with starting balances (default: bundled sample).",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="Path to SQLite database file.",
    )
    parser.add_argument(
        "--export-month",
        type=str,
        default=None,
        help="Export a monthly report for YYYY-MM (or 'latest').",
    )
    parser.add_argument(
        "--export-format",
        choices=("md", "html", "csv", "all"),
        default="md",
        help="Format for --export-month output (default: md).",
    )
    parser.add_argument(
        "--export-dir",
        type=Path,
        default=Path("reports"),
        help="Directory to write exported reports (default: ./reports).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Run the pipeline, print summaries, and optionally export monthly reports."""
    args = build_parser().parse_args(argv)
    result = run_pipeline(
        transactions_path=args.transactions,
        budget_path=args.budget,
        accounts_path=args.accounts,
        db_path=args.db,
    )
    print("Personal Finance Dashboard — Ledger Summary")
    print(sandbox_status())
    print()
    print("Monthly trends")
    print(result.trends.to_string(index=False) if not result.trends.empty else "  none")
    print()
    print("Net worth trajectory")
    print(result.net_worth.to_string(index=False) if not result.net_worth.empty else "  none")
    print()
    print("Recurring charges")
    print(result.recurring.to_string(index=False) if not result.recurring.empty else "  none")
    print()
    print("Budget vs actual")
    print(result.budget.to_string(index=False) if not result.budget.empty else "  none")

    if args.export_month:
        target = None if args.export_month.lower() == "latest" else args.export_month
        args.export_dir.mkdir(parents=True, exist_ok=True)
        label = target or (
            str(result.trends.iloc[-1]["year_month"]) if not result.trends.empty else "report"
        )
        formats = ("md", "html", "csv") if args.export_format == "all" else (args.export_format,)
        written: list[Path] = []
        for fmt in formats:
            out_path = args.export_dir / f"finance_report_{label}.{fmt}"
            if fmt == "md":
                out_path.write_text(
                    export_monthly_report_markdown(result, year_month=target), encoding="utf-8"
                )
            elif fmt == "html":
                out_path.write_text(
                    export_monthly_report_html(result, year_month=target), encoding="utf-8"
                )
            elif fmt == "csv":
                out_path.write_text(
                    export_monthly_report_csv(result, year_month=target), encoding="utf-8"
                )
            written.append(out_path)
        print()
        print("Exported reports:")
        for path in written:
            print(f"  - {path}")


if __name__ == "__main__":
    main()
