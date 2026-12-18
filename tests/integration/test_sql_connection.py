"""Integration: a real SQL Server accepts the connection and reports Express."""

from __future__ import annotations

import pytest

from rpdw.db import connection

pytestmark = pytest.mark.integration


def test_sql_server_reports_express_edition() -> None:
    with connection() as conn:
        row = (
            conn.cursor()
            .execute("SELECT CAST(SERVERPROPERTY('Edition') AS nvarchar(128)), DB_NAME()")
            .fetchone()
        )
    assert row is not None
    assert "Express Edition" in str(row[0])
    assert str(row[1]) == "master"


def test_sql_server_version_is_2022() -> None:
    with connection() as conn:
        row = conn.cursor().execute("SELECT @@VERSION").fetchone()
    assert row is not None
    assert "SQL Server 2022" in str(row[0])


def test_select_one_round_trip() -> None:
    with connection() as conn:
        row = conn.cursor().execute("SELECT 1").fetchone()
    assert row is not None
    assert int(row[0]) == 1
