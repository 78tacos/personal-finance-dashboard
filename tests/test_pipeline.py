"""Tests for SQLite connection cleanup in the pipeline."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from personal_finance_dashboard import pipeline
from personal_finance_dashboard.db import connect as real_connect


def test_run_pipeline_closes_sqlite_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[sqlite3.Connection] = []

    def tracking_connect(path: str | Path) -> sqlite3.Connection:
        conn = real_connect(path)
        opened.append(conn)
        return conn

    monkeypatch.setattr(pipeline, "connect", tracking_connect)

    pipeline.run_pipeline(db_path=tmp_path / "finance.db")

    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        opened[0].execute("SELECT 1")


def test_run_pipeline_closes_sqlite_connection_on_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[sqlite3.Connection] = []

    def tracking_connect(path: str | Path) -> sqlite3.Connection:
        conn = real_connect(path)
        opened.append(conn)
        return conn

    def failing_replace(*_args, **_kwargs) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(pipeline, "connect", tracking_connect)
    monkeypatch.setattr(pipeline, "replace_transactions", failing_replace)

    with pytest.raises(RuntimeError, match="boom"):
        pipeline.run_pipeline(db_path=tmp_path / "finance.db")

    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        opened[0].execute("SELECT 1")
