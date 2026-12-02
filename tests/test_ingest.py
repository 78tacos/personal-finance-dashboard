"""Tests for CSV transaction ingest normalization."""

from pathlib import Path

import pandas as pd

from personal_finance_dashboard.ingest import load_transactions_csv


def test_blank_description_and_account_are_empty_strings(tmp_path: Path) -> None:
    csv_path = tmp_path / "blank_cells.csv"
    csv_path.write_text(
        "date,description,amount,account\n"
        "2025-01-01,,-10.00,Checking\n"
        "2025-01-02,Coffee,-5.00,\n"
        "2025-01-03,  ,-1.00,  \n",
        encoding="utf-8",
    )

    frame = load_transactions_csv(csv_path)

    assert list(frame["description"]) == ["", "Coffee", ""]
    assert list(frame["account"]) == ["Checking", "", ""]
    assert "nan" not in set(frame["description"])
    assert "nan" not in set(frame["account"])
    assert not frame["description"].isna().any()
    assert not frame["account"].isna().any()


def test_missing_required_column_raises(tmp_path: Path) -> None:
    csv_path = tmp_path / "missing_col.csv"
    csv_path.write_text("date,description,amount\n2025-01-01,Coffee,-5.00\n", encoding="utf-8")

    try:
        load_transactions_csv(csv_path)
    except ValueError as exc:
        assert "account" in str(exc)
    else:
        raise AssertionError("expected ValueError for missing account column")


def test_populated_cells_still_strip(tmp_path: Path) -> None:
    csv_path = tmp_path / "spaces.csv"
    csv_path.write_text(
        "date,description,amount,account\n"
        "2025-02-01,  Grocery Mart  ,-12.34,  Checking  \n",
        encoding="utf-8",
    )

    frame = load_transactions_csv(csv_path)

    assert frame.loc[0, "description"] == "Grocery Mart"
    assert frame.loc[0, "account"] == "Checking"
    assert frame.loc[0, "amount"] == -12.34
    assert pd.Timestamp(frame.loc[0, "date"]) == pd.Timestamp("2025-02-01")
