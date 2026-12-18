"""Print SQL Server version and edition over pyodbc. All data is synthetic."""

from __future__ import annotations

import sys

from rpdw.db import connection


def main() -> int:
    with connection() as conn:
        row = (
            conn.cursor()
            .execute(
                "SELECT @@VERSION, CAST(SERVERPROPERTY('Edition') AS nvarchar(128)), DB_NAME()"
            )
            .fetchone()
        )
    if row is None:
        print("pyodbc-smoke: no row returned", file=sys.stderr)
        return 1
    version = str(row[0])
    edition = str(row[1])
    database = str(row[2])
    print("pyodbc-smoke: OK")
    print(f"version: {version.splitlines()[0]}")
    print(f"edition: {edition}")
    print(f"database: {database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
