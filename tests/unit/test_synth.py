"""Behaviour tests for the deterministic synthetic generator. All data is synthetic."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
from datetime import datetime
from pathlib import Path
from typing import cast

from alembic.config import Config
from alembic.script import ScriptDirectory

import rpdw.migrations
import rpdw.synth as synth

MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent


def _raw_tables() -> dict[str, tuple[str, ...]]:
    # Derived from the graph: the declaring revision is not necessarily the head.
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    directory = ScriptDirectory.from_config(cfg)
    for script in directory.walk_revisions():
        spec = importlib.util.spec_from_file_location("rpdw_revision", script.path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        declared = getattr(module, "RAW_TABLES", None)
        if declared is not None:
            return cast(dict[str, tuple[str, ...]], declared)
    raise AssertionError("no revision declares RAW_TABLES")


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_same_seed_is_byte_identical(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    synth.generate(synth.DEFAULT_SEED, 200, a)
    synth.generate(synth.DEFAULT_SEED, 200, b)
    names = [f"{t}.csv" for t in synth.OUTPUT_COLUMNS] + ["manifest.json"]
    assert all((a / n).read_bytes() == (b / n).read_bytes() for n in names)


def test_different_seed_changes_output(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    synth.generate(synth.DEFAULT_SEED, 200, a)
    synth.generate(synth.DEFAULT_SEED + 1, 200, b)
    assert (a / "result.csv").read_bytes() != (b / "result.csv").read_bytes()


def test_at_least_three_sites(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, 200, tmp_path)
    sites = {row["site_code"] for row in _read(tmp_path / "site.csv")}
    assert len(sites) >= 3


def test_output_columns_match_raw_contract() -> None:
    assert synth.OUTPUT_COLUMNS == _raw_tables()


def test_manifest_hashes_and_counts_match_files(tmp_path: Path) -> None:
    manifest = synth.generate(synth.DEFAULT_SEED, 200, tmp_path)
    files = cast(list[dict[str, object]], manifest["files"])
    for entry in files:
        path = tmp_path / str(entry["file"])
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["content_sha256"]
        assert len(_read(path)) == entry["row_count"]


def test_result_grain_is_unique(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, 500, tmp_path)
    rows = _read(tmp_path / "result.csv")
    grain = {(row["specimen_id"], row["test_code"]) for row in rows}
    assert len(grain) == len(rows)


def test_result_count_matches_panel_membership(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, 500, tmp_path)
    expected = 0
    for specimen in _read(tmp_path / "specimen.csv"):
        at = datetime.fromisoformat(specimen["received_at_utc"])
        versions = [
            p
            for p in synth.PANEL_VERSIONS
            if p.panel_code == specimen["panel_code"] and p.valid_from <= at
        ]
        expected += len(max(versions, key=lambda p: p.valid_from).members)
    assert len(_read(tmp_path / "result.csv")) == expected


def test_clean_timestamps_are_ordered(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, 500, tmp_path)
    received = {s["specimen_id"]: s["received_at_utc"] for s in _read(tmp_path / "specimen.csv")}
    for row in _read(tmp_path / "result.csv"):
        chain = [
            received[row["specimen_id"]],
            row["resulted_at_utc"],
            row["authorised_at_utc"],
            row["reported_at_utc"],
        ]
        present = [value for value in chain if value]
        assert present == sorted(present)


def test_volume_within_budget(tmp_path: Path) -> None:
    manifest = synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path)
    assert cast(int, manifest["total_bytes"]) < synth.VOLUME_BUDGET_BYTES
