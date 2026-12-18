"""Alembic environment for the warehouse.

The URL is derived at runtime from rpdw.db so no credential lives in a config file.
Alembic owns the schemas and the raw/audit tables; dbt owns staging and core
relations (D7). target_metadata stays None permanently: the ORM models are read
mappings over dbt-owned relations and never emit DDL (D36).
"""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, pool

from rpdw.db import engine_url

config = context.config
target_metadata = None


def _database() -> str:
    return config.get_main_option("rpdw_database") or "rpdw"


def run_migrations_offline() -> None:
    # The rendered URL is passed to the context only; it is not emitted into the
    # generated SQL script.
    context.configure(
        url=engine_url(_database()).render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(engine_url(_database()), poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
