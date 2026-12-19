"""Integration: quarantine reconciles to the committed manifest and re-runs cleanly."""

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


@pytest.fixture(scope="module")
def defect_warehouse(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    name = f"rpdw_dqa_{uuid.uuid4().hex[:8]}"
    admin = create_engine(engine_url("master"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE [{name}]"))
        cfg = Config()
        cfg.set_main_option("script_location", str(MIGRATIONS))
        cfg.set_main_option("rpdw_database", name)
        command.upgrade(cfg, "head")
        batch = tmp_path_factory.mktemp("dqa-batch")
        synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, batch, defects=True)
        etl.load(batch, database=name)
        env = dict(os.environ)
        env["RPDW_DBT_DATABASE"] = name
        profiles = tmp_path_factory.mktemp("dqa-profiles")
        (profiles / "profiles.yml").write_text(
            (DBT / "profiles.example.yml").read_text(encoding="utf-8"), encoding="utf-8"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from dbt.cli.main import cli; cli()",
                "build",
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
        yield name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"))
            conn.execute(text(f"DROP DATABASE [{name}]"))
        admin.dispose()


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


def test_quarantine_counts_reconcile_to_the_committed_manifest(defect_warehouse: str) -> None:
    counts = dqa.run(database=defect_warehouse)
    assert counts == EXPECTED
    assert _quarantine_counts(defect_warehouse) == EXPECTED
    assert sum(counts.values()) == MANIFEST["total_defects"]


def test_every_quarantined_row_carries_its_payload_and_attribution(defect_warehouse: str) -> None:
    dqa.run(database=defect_warehouse)
    engine = create_engine(engine_url(defect_warehouse))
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


def test_rerunning_dqa_is_idempotent(defect_warehouse: str) -> None:
    first = dqa.run(database=defect_warehouse)
    before = _quarantine_counts(defect_warehouse)
    second = dqa.run(database=defect_warehouse)
    assert second == first
    assert _quarantine_counts(defect_warehouse) == before
