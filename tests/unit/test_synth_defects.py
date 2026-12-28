"""Behaviour tests for opt-in defect injection. All data is synthetic."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import cast

import pytest

import rpdw.synth as synth
from rpdw.domain import valid_specimen_types

ROOT = Path(__file__).resolve().parents[2]
COMMITTED_MANIFEST = ROOT / "docs" / "evidence" / "stage-05-expected-defects.json"


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _reference(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path, defects=True)


def test_defects_disabled_leaves_clean_output(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path, defects=False)
    assert not (tmp_path / "defects.json").exists()
    rows = _read(tmp_path / "result.csv")
    assert all(row["test_code"] for row in rows)
    assert len({(r["specimen_id"], r["test_code"]) for r in rows}) == len(rows)


def test_defect_report_matches_committed_manifest(tmp_path: Path) -> None:
    _reference(tmp_path)
    emitted = cast(
        dict[str, object], json.loads((tmp_path / "defects.json").read_text(encoding="utf-8"))
    )
    committed = cast(dict[str, object], json.loads(COMMITTED_MANIFEST.read_text(encoding="utf-8")))
    assert emitted == committed


def test_injected_defect_counts_match_manifest(tmp_path: Path) -> None:
    _reference(tmp_path)
    report = cast(
        dict[str, object], json.loads((tmp_path / "defects.json").read_text(encoding="utf-8"))
    )
    classes = cast(list[dict[str, object]], report["classes"])
    expected = {cast(str, c["class"]): cast(int, c["count"]) for c in classes}
    results = _read(tmp_path / "result.csv")
    specimens = _read(tmp_path / "specimen.csv")
    received = {s["specimen_id"]: s["received_at_utc"] for s in specimens}
    grains = {(r["specimen_id"], r["test_code"]) for r in results}
    negative = sum(
        1
        for r in results
        if r["resulted_at_utc"] not in ("", synth.INVALID_TIMESTAMP)
        and r["resulted_at_utc"] < received[r["specimen_id"]]
    )
    observed = {
        "missing_test_code": sum(1 for r in results if r["test_code"] == ""),
        "invalid_timestamp": sum(
            1 for r in results if r["resulted_at_utc"] == synth.INVALID_TIMESTAMP
        ),
        "negative_turnaround": negative,
        "duplicate_result": len(results) - len(grains),
        "unknown_site": sum(1 for s in specimens if s["site_code"] == synth.UNKNOWN_SITE_CODE),
        "over_length_code": sum(1 for s in specimens if len(s["specimen_type_code"]) > 20),
        "invalid_specimen_for_panel": sum(
            1
            for s in specimens
            if len(s["specimen_type_code"]) <= 20
            and s["specimen_type_code"] not in valid_specimen_types(s["panel_code"])
        ),
    }
    assert observed == expected


def test_defects_are_deterministic(tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, a, defects=True)
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, b, defects=True)
    names = [f"{t}.csv" for t in synth.OUTPUT_COLUMNS] + ["manifest.json", "defects.json"]
    assert all((a / n).read_bytes() == (b / n).read_bytes() for n in names)


def test_defects_below_minimum_scale_raise(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="specimens"):
        synth.generate(synth.DEFAULT_SEED, synth.MIN_DEFECT_SPECIMENS - 1, tmp_path, defects=True)
