"""Integration: the ETL lands raw idempotently; the full path double-runs to zero delta.

The scratch database is Alembic-upgraded and the generator produces a clean batch.
Audit rows are compared by id, never by timestamp (test-strategy). audit.event is
append-only by design, and so is its core projection: both are excluded from the
zero-delta snapshot and asserted to grow in step instead (D51, D87).

dbt is invoked with `run`, not `build`: these tests assert what landed and what the
star contains, so they need the relations materialised, not the test suite re-run.
Test execution is proven once, in test_dbt_build_creates_the_star (D100).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

import rpdw.migrations
from rpdw import audit, etl, synth
from rpdw.db import connection, engine_url
from rpdw.models import Base

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent
RAW_TABLES = set(synth.OUTPUT_COLUMNS)
CORE_TABLES = {table.name for table in Base.metadata.tables.values()}
# Append-only core projections grow by design, so they leave the zero-delta snapshot
# and are asserted to grow exactly in step with their source instead (D87).
APPEND_ONLY_CORE = {"fact_audit_event"}


@pytest.fixture(scope="module")
def scratch_database() -> Iterator[str]:
    name = f"rpdw_etl_{uuid.uuid4().hex[:8]}"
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
def clean_batch(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("etl-batch")
    synth.generate(synth.DEFAULT_SEED, 300, directory)
    return directory


@pytest.fixture(scope="module")
def profiles_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("etl-profiles")
    example = (DBT / "profiles.example.yml").read_text(encoding="utf-8")
    (directory / "profiles.yml").write_text(example, encoding="utf-8")
    return directory


def _materialise(database: str, profiles: Path) -> None:
    env = dict(os.environ)
    env["RPDW_DBT_DATABASE"] = database
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from dbt.cli.main import cli; cli()",
            "run",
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
    assert result.returncode == 0, result.stdout + result.stderr


def _state(database: str) -> dict[str, tuple[int, object]]:
    targets = [("raw", "landing_batch")]
    targets += [("raw", table) for table in sorted(RAW_TABLES)]
    targets += [("core", table) for table in sorted(CORE_TABLES - APPEND_ONLY_CORE)]
    engine = create_engine(engine_url(database))
    try:
        state: dict[str, tuple[int, object]] = {}
        with engine.connect() as conn:
            for schema, table in targets:
                row = conn.execute(
                    text(
                        f"SELECT COUNT(*), CHECKSUM_AGG(BINARY_CHECKSUM(*)) "
                        f"FROM [{schema}].[{table}]"
                    )
                ).one()
                state[f"{schema}.{table}"] = (int(row[0]), row[1])
        return state
    finally:
        engine.dispose()


def _audit_counts(database: str) -> tuple[int, int]:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            source = int(conn.execute(text("SELECT COUNT(*) FROM audit.event")).scalar_one())
            projected = int(
                conn.execute(text("SELECT COUNT(*) FROM core.fact_audit_event")).scalar_one()
            )
        return source, projected
    finally:
        engine.dispose()


def test_load_lands_batches_payload_and_attributed_audit(
    scratch_database: str, clean_batch: Path
) -> None:
    landed = etl.load(clean_batch, database=scratch_database)
    assert set(landed) == RAW_TABLES
    engine = create_engine(engine_url(scratch_database))
    try:
        with engine.connect() as conn:
            batches = conn.execute(text("SELECT COUNT(*) FROM raw.landing_batch")).scalar_one()
            assert int(batches) == len(RAW_TABLES)
            for table in sorted(RAW_TABLES):
                count = conn.execute(text(f"SELECT COUNT(*) FROM raw.[{table}]")).scalar_one()
                assert int(count) == landed[table]
            expected = conn.execute(
                text("SELECT SUSER_SNAME(), CONNECTIONPROPERTY('client_net_address')")
            ).one()
            rows = conn.execute(
                text("SELECT account, action, client_address FROM audit.event")
            ).all()
            assert len(rows) == len(RAW_TABLES)
            for row in rows:
                assert row[0] == expected[0]
                assert row[1] == "etl.load"
                assert row[2] == expected[1]
    finally:
        engine.dispose()


def test_double_run_is_zero_delta(
    scratch_database: str, clean_batch: Path, profiles_dir: Path
) -> None:
    assert APPEND_ONLY_CORE <= CORE_TABLES
    _materialise(scratch_database, profiles_dir)
    before = _state(scratch_database)
    audit_before, projected_before = _audit_counts(scratch_database)
    assert projected_before == audit_before
    etl.load(clean_batch, database=scratch_database)
    _materialise(scratch_database, profiles_dir)
    assert _state(scratch_database) == before
    # The audit trail is append-only: it grows by exactly one row per landed table,
    # and its core projection grows in step rather than being silently ignored.
    audit_after, projected_after = _audit_counts(scratch_database)
    assert audit_after == audit_before + len(RAW_TABLES)
    assert projected_after == projected_before + len(RAW_TABLES)
    assert projected_after == audit_after


def test_audit_outside_run_is_null_in_the_database(scratch_database: str) -> None:
    with connection(database=scratch_database) as conn:
        ceiling = conn.execute("SELECT ISNULL(MAX(event_id), 0) FROM audit.event").fetchone()
        assert ceiling is not None
        account_row = conn.execute("SELECT SUSER_SNAME()").fetchone()
        assert account_row is not None
        audit.write_audit(
            conn, account=str(account_row[0]), action="etl.test", detail="outside a run"
        )
        row = conn.execute(
            "SELECT client_address FROM audit.event WHERE event_id > ?", (int(ceiling[0]),)
        ).fetchone()
        assert row is not None
        assert row[0] is None


def test_duplicate_business_keys_land_and_reland_with_zero_delta(
    scratch_database: str, clean_batch: Path, profiles_dir: Path
) -> None:
    # D53 regression: a batch carrying duplicate business keys must land, and land
    # again, without the MERGE 8672 that the natural-key landing key used to raise.
    result_csv = clean_batch / "result.csv"
    lines = result_csv.read_text(encoding="utf-8").splitlines(keepends=True)
    result_csv.write_text("".join(lines) + lines[1], encoding="utf-8", newline="")
    manifest_path = clean_batch / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for entry in manifest["files"]:
        if entry["source_name"] == "result":
            entry["row_count"] += 1
            entry["content_sha256"] = hashlib.sha256(result_csv.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    etl.load(clean_batch, database=scratch_database)
    _materialise(scratch_database, profiles_dir)
    before = _state(scratch_database)
    etl.load(clean_batch, database=scratch_database)
    _materialise(scratch_database, profiles_dir)
    assert _state(scratch_database) == before
