"""Unit tests for recurrence detection, CSV ingestion, and empty-trends dashboard."""

from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

from personal_finance_dashboard.ingest import load_transactions_csv
from personal_finance_dashboard.pipeline import PipelineResult
from personal_finance_dashboard.recurrences import COLUMNS, find_recurring


def test_find_recurring_returns_typed_empty_frame_when_none_recur() -> None:
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-01", "2025-01-15"]),
            "description": ["COFFEE SHOP", "BOOKSTORE"],
            "amount": [-5.0, -20.0],
            "category": ["Dining", "Shopping"],
        }
    )
    recurring = find_recurring(frame)
    assert recurring.empty
    assert list(recurring.columns) == COLUMNS


def test_find_recurring_handles_all_null_categories() -> None:
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-01", "2025-02-01"]),
            "description": ["STREAMING", "STREAMING"],
            "amount": [-15.0, -15.0],
            "category": [None, None],
        }
    )
    recurring = find_recurring(frame)
    assert len(recurring) == 1
    assert recurring.iloc[0]["category"] == "Other"


def test_load_transactions_csv_rejects_missing_or_blank_text(tmp_path: Path) -> None:
    missing_desc = tmp_path / "missing_desc.csv"
    missing_desc.write_text(
        "date,description,amount,account\n2025-01-01,,-10.0,checking\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="description"):
        load_transactions_csv(missing_desc)

    blank_acct = tmp_path / "blank_acct.csv"
    blank_acct.write_text(
        "date,description,amount,account\n2025-01-01,COFFEE,-5.0,   \n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="account"):
        load_transactions_csv(blank_acct)


def test_load_transactions_csv_allows_empty_csv(tmp_path: Path) -> None:
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("date,description,amount,account\n", encoding="utf-8")
    frame = load_transactions_csv(empty_csv)
    assert frame.empty
    assert list(frame.columns) == ["date", "description", "amount", "account"]


def test_app_handles_empty_trends(monkeypatch: pytest.MonkeyPatch) -> None:
    metrics: list[tuple[str, str]] = []
    bar_charts: list[object] = []

    class DummyCol:
        def metric(self, label: str, value: str) -> None:
            metrics.append((label, value))

    fake_st = types.SimpleNamespace(
        set_page_config=lambda **_kwargs: None,
        title=lambda *_args, **_kwargs: None,
        caption=lambda *_args, **_kwargs: None,
        info=lambda *_args, **_kwargs: None,
        columns=lambda n: [DummyCol() for _ in range(n)],
        subheader=lambda *_args, **_kwargs: None,
        bar_chart=lambda data: bar_charts.append(data),
        dataframe=lambda *_args, **_kwargs: None,
    )
    monkeypatch.setitem(sys.modules, "streamlit", fake_st)
    sys.modules.pop("personal_finance_dashboard.app", None)
    app = importlib.import_module("personal_finance_dashboard.app")

    empty_result = PipelineResult(
        transactions=pd.DataFrame(columns=["date", "description", "amount", "account", "category"]),
        trends=pd.DataFrame(columns=["year_month", "income", "expenses", "net"]),
        recurring=pd.DataFrame(columns=COLUMNS),
        budget=pd.DataFrame(columns=["category", "budgeted", "actual", "variance"]),
    )
    monkeypatch.setattr(app, "run_pipeline", lambda: empty_result)

    app.main()
    assert metrics == [
        ("Latest month income", "$0.00"),
        ("Latest month expenses", "$0.00"),
        ("Latest month net", "$0.00"),
    ]
    assert bar_charts == []
