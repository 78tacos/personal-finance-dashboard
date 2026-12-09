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
    plotly_charts: list[object] = []

    class DummyContext:
        def __enter__(self) -> DummyContext:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

        def metric(self, label: str, value: str, **_kwargs: object) -> None:
            metrics.append((label, value))

        def selectbox(self, _label: str, options=(), **_kwargs: object):
            return options[0] if options else None

        def text_input(self, *_args: object, **_kwargs: object) -> str:
            return ""

        def number_input(self, *_args: object, value: int = 10, **_kwargs: object) -> int:
            return value

        def checkbox(self, *_args: object, value: bool = False, **_kwargs: object) -> bool:
            return value

        def button(self, *_args: object, **_kwargs: object) -> bool:
            return False

    def _columns(spec: int | list[int]) -> list[DummyContext]:
        count = spec if isinstance(spec, int) else len(spec)
        return [DummyContext() for _ in range(count)]

    fake_st = types.SimpleNamespace(
        set_page_config=lambda **_kwargs: None,
        title=lambda *_args, **_kwargs: None,
        caption=lambda *_args, **_kwargs: None,
        header=lambda *_args, **_kwargs: None,
        subheader=lambda *_args, **_kwargs: None,
        info=lambda *_args, **_kwargs: None,
        success=lambda *_args, **_kwargs: None,
        error=lambda *_args, **_kwargs: None,
        divider=lambda *_args, **_kwargs: None,
        sidebar=DummyContext(),
        radio=lambda _label, options, index=0, **_kwargs: options[index],
        file_uploader=lambda *_args, **_kwargs: None,
        date_input=lambda *_args, **_kwargs: (),
        multiselect=lambda _label, options=(), default=(), **_kwargs: list(default),
        selectbox=lambda _label, options=(), index=0, **_kwargs: (
            options[index] if options else None
        ),
        text_input=lambda *_args, **_kwargs: "",
        button=lambda *_args, **_kwargs: False,
        download_button=lambda *_args, **_kwargs: False,
        form=lambda *_args, **_kwargs: DummyContext(),
        form_submit_button=lambda *_args, **_kwargs: False,
        columns=_columns,
        tabs=lambda labels: [DummyContext() for _ in labels],
        plotly_chart=lambda fig, **_kwargs: plotly_charts.append(fig),
        dataframe=lambda *_args, **_kwargs: None,
        rerun=lambda: None,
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
    monkeypatch.setattr(app, "run_pipeline", lambda **_kwargs: empty_result)
    monkeypatch.setattr(app, "_load_db_rules", lambda *_args, **_kwargs: [])

    app.main()
    assert metrics == [
        ("Latest Month Income", "$0.00"),
        ("Latest Month Expenses", "$0.00"),
        ("Latest Month Net", "$0.00"),
        ("Savings Rate", "0.0%"),
        ("Net Worth", "$0.00"),
    ]
    assert len(plotly_charts) >= 3
