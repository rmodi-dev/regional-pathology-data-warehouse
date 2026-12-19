"""Unit checks for connection-helper failure modes and the loopback default."""

from __future__ import annotations

import pytest

from rpdw.db import DEFAULT_HOST, connect


def test_missing_password_is_rejected_before_connecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Isolate from any ambient repo-root .env: this contract is the environment-only
    # fail-fast path. Otherwise _load_dotenv() re-supplies the password from .env on a
    # provisioned host (the VM) and connect() would reach the driver instead of raising.
    monkeypatch.setattr("rpdw.db._load_dotenv", lambda: None)
    monkeypatch.delenv("MSSQL_SA_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="MSSQL_SA_PASSWORD"):
        connect()


def test_default_host_is_ipv4_loopback() -> None:
    # The compose port binds 127.0.0.1 only, and ODBC Driver 18 stalls on the
    # hostname "localhost"; the default must stay the explicit IPv4 literal.
    assert DEFAULT_HOST == "127.0.0.1"
