"""Integration: the baseline round-trips on a real SQL Server, on a scratch database.

A scratch database is used so the round-trip never destroys the working warehouse.
The expected head is derived from ScriptDirectory, never written as a literal.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

import rpdw.migrations
from rpdw.db import engine_url

pytestmark = pytest.mark.integration

MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent
SCHEMAS = ("raw", "staging", "core", "audit")


def _config(database: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.set_main_option("rpdw_database", database)
    return cfg


@pytest.fixture(scope="module")
def scratch_database() -> Iterator[str]:
    name = f"rpdw_mig_{uuid.uuid4().hex[:8]}"
    admin = create_engine(engine_url("master"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE [{name}]"))
        yield name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
            conn.execute(text(f"DROP DATABASE [{name}]"))
        admin.dispose()


def _state(database: str) -> tuple[str, set[str], set[str]]:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            version = str(conn.execute(text("SELECT version_num FROM alembic_version")).scalar())
            schemas = {
                str(row) for row in conn.execute(text("SELECT name FROM sys.schemas")).scalars()
            }
            tables = {
                str(row)
                for row in conn.execute(
                    text(
                        "SELECT s.name + '.' + t.name FROM sys.tables t "
                        "JOIN sys.schemas s ON s.schema_id = t.schema_id"
                    )
                ).scalars()
            }
        return version, schemas, tables
    finally:
        engine.dispose()


def _schema_names(database: str) -> set[str]:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            return {
                str(row) for row in conn.execute(text("SELECT name FROM sys.schemas")).scalars()
            }
    finally:
        engine.dispose()


def test_upgrade_creates_schemas_and_tables(scratch_database: str) -> None:
    cfg = _config(scratch_database)
    command.upgrade(cfg, "head")
    expected = ScriptDirectory.from_config(cfg).get_current_head()
    version, schemas, tables = _state(scratch_database)
    assert version == expected
    assert set(SCHEMAS) <= schemas
    assert {"raw.landing_batch", "audit.event"} <= tables


def test_downgrade_then_upgrade_round_trips(scratch_database: str) -> None:
    cfg = _config(scratch_database)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert not (set(SCHEMAS) & _schema_names(scratch_database))
    command.upgrade(cfg, "head")
    expected = ScriptDirectory.from_config(cfg).get_current_head()
    version, schemas, _ = _state(scratch_database)
    assert version == expected
    assert set(SCHEMAS) <= schemas
