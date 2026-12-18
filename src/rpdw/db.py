"""SQL Server connection helpers for the warehouse. All data is synthetic."""

from __future__ import annotations

import os
from collections.abc import Generator
from contextlib import contextmanager

import pyodbc

DEFAULT_DRIVER = "{ODBC Driver 18 for SQL Server}"
DEFAULT_HOST = "localhost"
DEFAULT_PORT = "1433"
DEFAULT_DATABASE = "master"


def _require_password() -> str:
    password = os.environ.get("MSSQL_SA_PASSWORD")
    if not password:
        raise RuntimeError("MSSQL_SA_PASSWORD is not set; set it in the environment or .env")
    return password


def _server() -> str:
    host = os.environ.get("MSSQL_HOST", DEFAULT_HOST)
    port = os.environ.get("MSSQL_PORT", DEFAULT_PORT)
    return f"{host},{port}"


def connect(*, database: str = DEFAULT_DATABASE, autocommit: bool = True) -> pyodbc.Connection:
    """Open a connection to SQL Server over ODBC Driver 18.

    ODBC Driver 18 encrypts by default. TrustServerCertificate is a
    development-only posture for the container's self-signed certificate
    (ADR 0005); it is not a production pattern. The password is passed as a
    keyword rather than embedded in a connection string that could be logged.
    """
    return pyodbc.connect(
        driver=DEFAULT_DRIVER,
        server=_server(),
        database=database,
        uid="sa",
        pwd=_require_password(),
        Encrypt="yes",
        TrustServerCertificate="yes",
        autocommit=autocommit,
        timeout=5,
    )


@contextmanager
def connection(
    *, database: str = DEFAULT_DATABASE, autocommit: bool = True
) -> Generator[pyodbc.Connection]:
    """Yield a connection and always close it."""
    conn = connect(database=database, autocommit=autocommit)
    try:
        yield conn
    finally:
        conn.close()
