"""Tests for monthly report exports and CLI flags."""

from __future__ import annotations

from pathlib import Path

from personal_finance_dashboard.cli import main as cli_main
from personal_finance_dashboard.pipeline import run_pipeline
from personal_finance_dashboard.report import (
    available_months,
    build_monthly_report,
    export_monthly_report_csv,
    export_monthly_report_html,
    export_monthly_report_markdown,
)


def test_monthly_report_builders_and_exporters(tmp_path: Path) -> None:
    result = run_pipeline(db_path=tmp_path / "finance.sqlite")
    months = available_months(result.transactions)
    assert months == ["2025-01", "2025-02", "2025-03"]

    summary = build_monthly_report(result, year_month="2025-02")
    assert summary.year_month == "2025-02"
    assert summary.income > 0
    assert summary.expenses > 0
    assert summary.net_worth is not None

    md = export_monthly_report_markdown(result, year_month="2025-02")
    assert "# Monthly Finance Report — 2025-02" in md
    assert "Budget vs. Actual" in md
    assert "Account Balances" in md

    html_doc = export_monthly_report_html(result, year_month="2025-02")
    assert "<!DOCTYPE html>" in html_doc
    assert "Monthly Finance Report — 2025-02" in html_doc

    csv_text = export_monthly_report_csv(result, year_month="2025-02")
    assert "date,description,amount,account,category" in csv_text
    assert "2025-02-" in csv_text
    assert "2025-01-" not in csv_text


def test_cli_export_all_formats(tmp_path: Path) -> None:
    out_dir = tmp_path / "exports"
    db_path = tmp_path / "cli.sqlite"
    cli_main(
        [
            "--db",
            str(db_path),
            "--export-month",
            "2025-03",
            "--export-format",
            "all",
            "--export-dir",
            str(out_dir),
        ]
    )
    assert (out_dir / "finance_report_2025-03.md").is_file()
    assert (out_dir / "finance_report_2025-03.html").is_file()
    assert (out_dir / "finance_report_2025-03.csv").is_file()
