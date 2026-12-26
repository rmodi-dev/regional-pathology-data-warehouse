"""Integration: dbt build creates the star on a scratch database, idempotently.

The scratch database is Alembic-upgraded first, so the raw payload contract and
the medallion schemas exist exactly as on the working warehouse. dbt runs as a
subprocess against a profile rendered from the committed example; the password
comes from the environment at runtime and never enters a committed file.

This module is the single place the full `build` runs, because it is the only test
whose subject is test execution itself. The idempotency test asserts the data, so it
materialises with `run` (D100).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
import yaml
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

import rpdw.migrations
from rpdw.db import engine_url
from rpdw.models import Base

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent
CORE_TABLES = {table.name for table in Base.metadata.tables.values()}


def _declared(folder: str, key: str) -> list[dict[str, object]]:
    # dbt discovers properties from every YAML file in a model folder, not only
    # schema.yml, so an expectation must span the same set the tool reads (D89).
    entries: list[dict[str, object]] = []
    for path in sorted((DBT / "models" / folder).glob("*.yml")):
        loaded = cast(dict[str, object], yaml.safe_load(path.read_text(encoding="utf-8")))
        entries.extend(cast(list[dict[str, object]], loaded.get(key, [])))
    return entries


@pytest.fixture(scope="module")
def scratch_database() -> Iterator[str]:
    name = f"rpdw_dbt_{uuid.uuid4().hex[:8]}"
    admin = create_engine(engine_url("master"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE [{name}]"))
        cfg = Config()
        cfg.set_main_option("script_location", str(MIGRATIONS))
        cfg.set_main_option("rpdw_database", name)
        command.upgrade(cfg, "head")
        yield name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
            conn.execute(text(f"DROP DATABASE [{name}]"))
        admin.dispose()


@pytest.fixture(scope="module")
def profiles_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("dbt-profiles")
    example = (DBT / "profiles.example.yml").read_text(encoding="utf-8")
    (directory / "profiles.yml").write_text(example, encoding="utf-8")
    return directory


def _run_dbt(args: list[str], database: str, profiles: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["RPDW_DBT_DATABASE"] = database
    # dbt-core 1.12 ships no dbt.__main__; call the console entry point directly,
    # exactly as the installed `dbt` script does, without relying on PATH.
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from dbt.cli.main import cli; cli()",
            *args,
            "--project-dir",
            str(DBT),
            "--profiles-dir",
            str(profiles),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
        check=False,
    )


def _core_state(database: str) -> dict[str, tuple[int, object]]:
    engine = create_engine(engine_url(database))
    try:
        state: dict[str, tuple[int, object]] = {}
        with engine.connect() as conn:
            for table in sorted(CORE_TABLES):
                row = conn.execute(
                    text(f"SELECT COUNT(*), CHECKSUM_AGG(BINARY_CHECKSUM(*)) FROM core.[{table}]")
                ).one()
                state[table] = (int(row[0]), row[1])
        return state
    finally:
        engine.dispose()


def _relations(database: str) -> tuple[set[str], set[str]]:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            tables = {
                str(row)
                for row in conn.execute(
                    text(
                        "SELECT t.name FROM sys.tables t "
                        "JOIN sys.schemas s ON s.schema_id = t.schema_id "
                        "WHERE s.name = 'core'"
                    )
                ).scalars()
            }
            views = {
                str(row)
                for row in conn.execute(
                    text(
                        "SELECT v.name FROM sys.views v "
                        "JOIN sys.schemas s ON s.schema_id = v.schema_id "
                        "WHERE s.name = 'staging'"
                    )
                ).scalars()
            }
        return tables, views
    finally:
        engine.dispose()


def test_dbt_build_creates_the_star(scratch_database: str, profiles_dir: Path) -> None:
    result = _run_dbt(["build"], scratch_database, profiles_dir)
    assert result.returncode == 0, result.stdout + result.stderr

    run_results = json.loads((DBT / "target" / "run_results.json").read_text(encoding="utf-8"))
    results = cast(list[dict[str, object]], run_results["results"])
    assert results
    assert all(entry["status"] in {"pass", "success"} for entry in results)

    declared_unit_tests = len(_declared("core", "unit_tests"))
    executed_unit_tests = sum(
        1 for entry in results if str(entry["unique_id"]).startswith("unit_test.")
    )
    assert executed_unit_tests == declared_unit_tests

    tables, views = _relations(scratch_database)
    assert tables == CORE_TABLES
    # Both model folders materialise into the staging schema (+schema: staging), and
    # each may carry more than one properties file, so the expectation spans every
    # declaration in both folders rather than one schema.yml each.
    expected_views: set[str] = set()
    for folder in ("staging", "dqa"):
        expected_views |= {str(model["name"]) for model in _declared(folder, "models")}
    assert views == expected_views


def test_dbt_build_is_idempotent(scratch_database: str, profiles_dir: Path) -> None:
    first = _run_dbt(["run"], scratch_database, profiles_dir)
    assert first.returncode == 0, first.stdout + first.stderr
    before = _core_state(scratch_database)
    second = _run_dbt(["run"], scratch_database, profiles_dir)
    assert second.returncode == 0, second.stdout + second.stderr
    after = _core_state(scratch_database)
    assert after == before
