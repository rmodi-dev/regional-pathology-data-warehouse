"""Run-scoped audit attribution for security-relevant actions. All data is synthetic.

Every audit row names the account, the action, the client address, a detail string
and a UTC timestamp (NFR-07). The client address is bound once per ETL run via a
context variable and read by the writer, so writes raised inside helper functions
are attributed too (D9). Outside a run the address is NULL; that contract is pinned
as its own test. The timestamp is assigned by the database (SYSUTCDATETIME default),
never by the caller.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar

import pyodbc

_client_address: ContextVar[str | None] = ContextVar("rpdw_audit_client_address", default=None)

AUDIT_INSERT = (
    "INSERT INTO audit.event (account, action, client_address, detail) VALUES (?, ?, ?, ?)"
)


@contextmanager
def run_context(client_address: str | None) -> Generator[None]:
    """Bind the client address for the duration of an ETL run; restore on exit."""
    token = _client_address.set(client_address)
    try:
        yield
    finally:
        _client_address.reset(token)


def current_client_address() -> str | None:
    """The address bound by the innermost run context, or None outside any run."""
    return _client_address.get()


def write_audit(conn: pyodbc.Connection, *, account: str, action: str, detail: str) -> None:
    """Append one audit row; the client address comes from the run context (D9)."""
    conn.execute(AUDIT_INSERT, (account, action, current_client_address(), detail))
