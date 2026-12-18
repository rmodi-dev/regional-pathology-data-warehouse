"""SQL Server connection helpers for the warehouse. All data is synthetic."""

from __future__ import annotations

import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pyodbc
from sqlalchemy.engine import URL

DEFAULT_DRIVER = "{ODBC Driver 18 for SQL Server}"
# ODBC Driver 18 stalls on the hostname "localhost" (HYT00 login timeout) even when the
# OS resolves it to IPv4 and a raw TCP connect succeeds. The explicit IPv4 loopback
# matches the compose bind, which publishes 127.0.0.1 only.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = "1433"
DEFAULT_DATABASE = "master"
WAREHOUSE_DATABASE = "rpdw"


def _load_dotenv() -> None:
    # Compose reads .env for the container; the Python process must see the same
    # secret. Load repo-root .env into the environment only for keys not already
    # set, so an explicit export always wins. Never required in CI (env is set there).
    if os.environ.get("MSSQL_SA_PASSWORD"):
        return
    env = Path(__file__).resolve().parents[2] / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _require_password() -> str:
    password = os.environ.get("MSSQL_SA_PASSWORD")
    if not password:
        raise RuntimeError("MSSQL_SA_PASSWORD is not set; set it in the environment or .env")
    return password


def host_port() -> tuple[str, int]:
    """Return the endpoint every client in this package targets."""
    _load_dotenv()
    host = os.environ.get("MSSQL_HOST", DEFAULT_HOST)
    port = int(os.environ.get("MSSQL_PORT", DEFAULT_PORT))
    return host, port


def _server() -> str:
    host, port = host_port()
    return f"{host},{port}"


def engine_url(database: str = DEFAULT_DATABASE) -> URL:
    """SQLAlchemy URL for the same endpoint the pyodbc helpers use.

    Built with URL.create so the password is carried as a field rather than
    interpolated into a string that could be logged. Encryption and the
    development-only certificate posture match connect() (ADR 0005).
    """
    host, port = host_port()
    return URL.create(
        "mssql+pyodbc",
        username="sa",
        password=_require_password(),
        host=host,
        port=port,
        database=database,
        query={
            "driver": "ODBC Driver 18 for SQL Server",
            "Encrypt": "yes",
            "TrustServerCertificate": "yes",
        },
    )


def connect(*, database: str = DEFAULT_DATABASE, autocommit: bool = True) -> pyodbc.Connection:
    """Open a connection to SQL Server over ODBC Driver 18.

    ODBC Driver 18 encrypts by default. TrustServerCertificate is a
    development-only posture for the container's self-signed certificate
    (ADR 0005); it is not a production pattern. The password is passed as a
    keyword rather than embedded in a connection string that could be logged.
    """
    _load_dotenv()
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
