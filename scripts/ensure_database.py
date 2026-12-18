"""Create the warehouse database if absent. Idempotent.

CREATE DATABASE cannot run inside the transaction Alembic wraps migrations in, so
database creation is a separate pre-step rather than a revision (D33).
"""

from __future__ import annotations

from sqlalchemy import create_engine, text

from rpdw.db import WAREHOUSE_DATABASE, engine_url


def main() -> int:
    engine = create_engine(engine_url("master"), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM sys.databases WHERE name = :name"),
                {"name": WAREHOUSE_DATABASE},
            ).scalar()
            if exists:
                print(f"database exists: {WAREHOUSE_DATABASE}")
                return 0
            # WAREHOUSE_DATABASE is a module constant, not user input.
            conn.execute(text(f"CREATE DATABASE [{WAREHOUSE_DATABASE}]"))
            print(f"database created: {WAREHOUSE_DATABASE}")
            return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
