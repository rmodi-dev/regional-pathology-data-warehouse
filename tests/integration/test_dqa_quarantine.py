"""Integration: quarantine reconciles, excludes, and returns remediated rows.

dbt is invoked with `run`, not `build`: every assertion here is about quarantine
contents or about what staging and core contain afterwards, so the relations must be
materialised, not the test suite re-run. Test execution is proven once, in
test_dbt_build_creates_the_star (D100).
"""

from __future__ import annotations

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
from rpdw import dqa, etl, synth
from rpdw.db import engine_url

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent
MANIFEST = json.loads(
    (ROOT / "docs" / "evidence" / "stage-05-expected-defects.json").read_text(encoding="utf-8")
)
EXPECTED = {entry["class"]: entry["count"] for entry in MANIFEST["classes"]}
TARGETS = {entry["class"]: entry["targets"] for entry in MANIFEST["classes"]}
# Registry extensions beyond the generator's injected classes are predicted zero on
# the reference seed; the gate tests that prediction rather than assuming it.
EXPECTED_ALL = EXPECTED | {rule.name: 0 for rule in dqa.RULES if rule.name not in EXPECTED}


@pytest.fixture(scope="module")
def scratch_database() -> Iterator[str]:
    name = f"rpdw_dqa_{uuid.uuid4().hex[:8]}"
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
    directory = tmp_path_factory.mktemp("dqa-profiles")
    (directory / "profiles.yml").write_text(
        (DBT / "profiles.example.yml").read_text(encoding="utf-8"), encoding="utf-8"
    )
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
        timeout=900,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture(scope="module")
def loaded_warehouse(
    scratch_database: str, profiles_dir: Path, tmp_path_factory: pytest.TempPathFactory
) -> str:
    batch = tmp_path_factory.mktemp("dqa-batch")
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, batch, defects=True)
    etl.load(batch, database=scratch_database)
    _materialise(scratch_database, profiles_dir)
    return scratch_database


def _scalar(database: str, sql: str) -> int:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            return int(conn.execute(text(sql)).scalar_one())
    finally:
        engine.dispose()


def _quarantine_counts(database: str) -> dict[str, int]:
    engine = create_engine(engine_url(database))
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text("SELECT rule_name, COUNT(*) FROM audit.quarantine GROUP BY rule_name")
            ).all()
        return {str(row[0]): int(row[1]) for row in rows}
    finally:
        engine.dispose()


def test_quarantine_counts_reconcile_to_the_committed_manifest(loaded_warehouse: str) -> None:
    counts = dqa.run(database=loaded_warehouse)
    assert counts == EXPECTED_ALL
    assert _quarantine_counts(loaded_warehouse) == EXPECTED
    assert sum(counts.values()) == MANIFEST["total_defects"]


def test_every_quarantined_row_carries_its_payload_and_attribution(loaded_warehouse: str) -> None:
    dqa.run(database=loaded_warehouse)
    engine = create_engine(engine_url(loaded_warehouse))
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT rule_name, dama_dimension, severity, source_relation, payload "
                    "FROM audit.quarantine"
                )
            ).all()
    finally:
        engine.dispose()
    assert rows
    for row in rows:
        assert str(row[1]) in dqa.DAMA_DIMENSIONS
        assert str(row[2]) == dqa.SEVERITY
        assert str(row[3]) in dqa.RELATIONS
        assert json.loads(str(row[4]))


def test_rerunning_dqa_is_idempotent(loaded_warehouse: str) -> None:
    first = dqa.run(database=loaded_warehouse)
    before = _quarantine_counts(loaded_warehouse)
    assert dqa.run(database=loaded_warehouse) == first
    assert _quarantine_counts(loaded_warehouse) == before


def test_quarantined_source_rows_are_excluded_from_staging(
    loaded_warehouse: str, profiles_dir: Path
) -> None:
    dqa.run(database=loaded_warehouse)
    _materialise(loaded_warehouse, profiles_dir)
    for relation, model in (("result", "stg_result"), ("specimen", "stg_specimen")):
        raw_rows = _scalar(loaded_warehouse, f"SELECT COUNT(*) FROM raw.{relation}")
        held = _scalar(
            loaded_warehouse,
            f"SELECT COUNT(*) FROM audit.quarantine WHERE source_relation = '{relation}'",
        )
        staged = _scalar(loaded_warehouse, f"SELECT COUNT(*) FROM staging.{model}")
        assert staged == raw_rows - held


def test_remediation_returns_rows_to_staging(loaded_warehouse: str, profiles_dir: Path) -> None:
    # Restore the injected missing test codes from the manifest, re-evaluate, and
    # confirm the rows return. The original state is restored afterwards so the
    # shared module warehouse is left as the other tests expect.
    dqa.run(database=loaded_warehouse)
    _materialise(loaded_warehouse, profiles_dir)
    before = _scalar(loaded_warehouse, "SELECT COUNT(*) FROM staging.stg_result")
    engine = create_engine(engine_url(loaded_warehouse), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            for target in TARGETS["missing_test_code"]:
                conn.execute(
                    text(
                        "UPDATE raw.result SET test_code = :code "
                        "WHERE specimen_id = :sid AND test_code = ''"
                    ),
                    {"code": target["test_code"], "sid": target["specimen_id"]},
                )
        repaired = dqa.run(database=loaded_warehouse)
        assert repaired["missing_test_code"] == 0
        _materialise(loaded_warehouse, profiles_dir)
        after = _scalar(loaded_warehouse, "SELECT COUNT(*) FROM staging.stg_result")
        assert after == before + EXPECTED["missing_test_code"]
        with engine.connect() as conn:
            for target in TARGETS["missing_test_code"]:
                conn.execute(
                    text(
                        "UPDATE raw.result SET test_code = '' "
                        "WHERE specimen_id = :sid AND test_code = :code"
                    ),
                    {"code": target["test_code"], "sid": target["specimen_id"]},
                )
        assert dqa.run(database=loaded_warehouse) == EXPECTED_ALL
        _materialise(loaded_warehouse, profiles_dir)
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def clean_warehouse(profiles_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    # A separate scratch warehouse: the clean path must be proven on clean data,
    # not inferred from the defect batch's per-class counts.
    name = f"rpdw_dqaclean_{uuid.uuid4().hex[:8]}"
    admin = create_engine(engine_url("master"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE [{name}]"))
        cfg = Config()
        cfg.set_main_option("script_location", str(MIGRATIONS))
        cfg.set_main_option("rpdw_database", name)
        command.upgrade(cfg, "head")
        batch = tmp_path_factory.mktemp("dqa-clean-batch")
        synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, batch)
        etl.load(batch, database=name)
        _materialise(name, profiles_dir)
        yield name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
            conn.execute(text(f"DROP DATABASE [{name}]"))
        admin.dispose()


def test_clean_path_quarantines_nothing_and_keeps_every_row(clean_warehouse: str) -> None:
    counts = dqa.run(database=clean_warehouse)
    assert counts == {rule: 0 for rule in EXPECTED_ALL}
    assert _quarantine_counts(clean_warehouse) == {}
    for relation, model in (("result", "stg_result"), ("specimen", "stg_specimen")):
        raw_rows = _scalar(clean_warehouse, f"SELECT COUNT(*) FROM raw.{relation}")
        staged = _scalar(clean_warehouse, f"SELECT COUNT(*) FROM staging.{model}")
        assert staged == raw_rows


def test_exception_fact_carries_site_and_detection_date(
    loaded_warehouse: str, profiles_dir: Path
) -> None:
    dqa.run(database=loaded_warehouse)
    _materialise(loaded_warehouse, profiles_dir)
    engine = create_engine(engine_url(loaded_warehouse))
    try:
        with engine.connect() as conn:
            total = int(
                conn.execute(text("SELECT COUNT(*) FROM core.fact_dqa_exception")).scalar_one()
            )
            null_site = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM core.fact_dqa_exception WHERE site_sk IS NULL")
                ).scalar_one()
            )
            null_date = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM core.fact_dqa_exception WHERE date_sk IS NULL")
                ).scalar_one()
            )
    finally:
        engine.dispose()
    assert total == MANIFEST["total_defects"]
    assert null_date == 0
    assert null_site == EXPECTED["unknown_site"]
