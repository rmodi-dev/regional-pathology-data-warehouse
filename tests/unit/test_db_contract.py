"""Unit checks for connection-helper failure modes."""

from __future__ import annotations

import pytest

from rpdw.db import connect


def test_missing_password_is_rejected_before_connecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MSSQL_SA_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="MSSQL_SA_PASSWORD"):
        connect()
