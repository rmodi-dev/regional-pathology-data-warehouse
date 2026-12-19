"""Contract tests for the raw landing layer. All data is synthetic."""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from rpdw import etl, synth


def _generate(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, 120, tmp_path)


def _rewrite_manifest(tmp_path: Path, data: dict[str, object]) -> None:
    (tmp_path / "manifest.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _manifest(tmp_path: Path) -> dict[str, object]:
    return cast(
        dict[str, object], json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    )


def test_natural_keys_cover_the_output_contract() -> None:
    assert set(etl.NATURAL_KEYS) == set(synth.OUTPUT_COLUMNS)
    for table, keys in etl.NATURAL_KEYS.items():
        assert keys
        assert set(keys) <= set(synth.OUTPUT_COLUMNS[table])


def test_empty_timestamp_cells_become_null() -> None:
    assert etl.map_cell("resulted_at_utc", "") is None
    assert etl.map_cell("received_at_utc", "") is None
    assert etl.map_cell("resulted_at_utc", "2026-01-01T00:00:00") == "2026-01-01T00:00:00"


def test_empty_code_cells_stay_empty() -> None:
    assert etl.map_cell("test_code", "") == ""
    assert etl.map_cell("site_code", "") == ""


def test_manifest_validation_accepts_generated_output(tmp_path: Path) -> None:
    _generate(tmp_path)
    sources = etl.load_manifest(tmp_path)
    assert {s.source_name for s in sources} == set(synth.OUTPUT_COLUMNS)


def test_manifest_validation_rejects_hash_mismatch(tmp_path: Path) -> None:
    _generate(tmp_path)
    target = tmp_path / "region.csv"
    target.write_bytes(target.read_bytes() + b"tamper\n")
    with pytest.raises(ValueError, match="hash"):
        etl.load_manifest(tmp_path)


def test_manifest_validation_rejects_row_count_mismatch(tmp_path: Path) -> None:
    _generate(tmp_path)
    data = _manifest(tmp_path)
    files = cast(list[dict[str, object]], data["files"])
    files[0]["row_count"] = cast(int, files[0]["row_count"]) + 1
    _rewrite_manifest(tmp_path, data)
    with pytest.raises(ValueError, match="row count"):
        etl.load_manifest(tmp_path)


def test_manifest_requires_every_raw_table(tmp_path: Path) -> None:
    _generate(tmp_path)
    data = _manifest(tmp_path)
    files = cast(list[dict[str, object]], data["files"])
    data["files"] = files[:-1]
    _rewrite_manifest(tmp_path, data)
    with pytest.raises(ValueError, match="every raw payload table"):
        etl.load_manifest(tmp_path)
