"""Contract tests for run-scoped audit attribution (D9, NFR-07)."""

from __future__ import annotations

from typing import cast

import pyodbc

from rpdw import audit


class _RecordingConnection:
    """Stub for the ODBC boundary: records execute calls, touches no database."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def execute(self, sql: str, parameters: tuple[object, ...]) -> object:
        self.calls.append((sql, parameters))
        return None


def _write(stub: _RecordingConnection) -> tuple[object, ...]:
    audit.write_audit(cast(pyodbc.Connection, stub), account="sa", action="etl.load", detail="d")
    return stub.calls[-1][1]


def test_client_address_is_null_outside_a_run() -> None:
    # The D9 null-for-non-run contract, pinned as its own test.
    params = _write(_RecordingConnection())
    assert params[2] is None


def test_writes_inside_helpers_are_attributed_to_the_run() -> None:
    stub = _RecordingConnection()
    with audit.run_context("10.0.0.9"):
        params = _write(stub)  # raised inside a helper, not at the bind site
    assert params[2] == "10.0.0.9"


def test_context_restores_null_after_the_run() -> None:
    stub = _RecordingConnection()
    with audit.run_context("10.0.0.9"):
        assert audit.current_client_address() == "10.0.0.9"
    assert audit.current_client_address() is None
    assert _write(stub)[2] is None


def test_nested_runs_restore_the_outer_address() -> None:
    with audit.run_context("outer"):
        with audit.run_context("inner"):
            assert audit.current_client_address() == "inner"
        assert audit.current_client_address() == "outer"
    assert audit.current_client_address() is None


def test_insert_targets_event_and_leaves_the_timestamp_to_the_database() -> None:
    stub = _RecordingConnection()
    _write(stub)
    sql = stub.calls[-1][0]
    assert "audit.event" in sql
    assert "(account, action, client_address, detail)" in sql
    assert "occurred_at_utc" not in sql
