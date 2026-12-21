"""Contract checks for the Power BI DAX measure registry against the SQL baseline."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "powerbi" / "measures.json"
EMITTER = ROOT / "scripts" / "emit_turnaround_percentiles.py"


def _registry() -> dict[str, object]:
    return cast(dict[str, object], json.loads(REGISTRY.read_text(encoding="utf-8")))


def _measures() -> list[dict[str, object]]:
    return cast(list[dict[str, object]], _registry()["measures"])


def _baseline_aliases() -> set[str]:
    return set(re.findall(r"AS (p(?:50|90)_[a-z_]+)", EMITTER.read_text(encoding="utf-8")))


def test_turnaround_measures_cover_the_sql_baseline_exactly() -> None:
    turnaround = [m for m in _measures() if m["kind"] == "turnaround"]
    assert {cast(str, m["baseline_column"]) for m in turnaround} == _baseline_aliases()


def test_percentile_measures_use_percentilex_inc_with_the_right_column_and_k() -> None:
    for m in _measures():
        if m["kind"] != "turnaround":
            continue
        baseline = cast(str, m["baseline_column"])
        dax = cast(str, m["dax"])
        interval = baseline[4:]
        k = "0.5" if baseline.startswith("p50_") else "0.9"
        assert "PERCENTILEX.INC" in dax
        assert f"fact_result[{interval}_minutes]" in dax
        assert dax.rstrip().endswith(f", {k})")


def test_percentile_measures_exclude_blank_interval_rows() -> None:
    # SQL PERCENTILE_CONT excludes NULLs; PERCENTILEX.INC includes blanks (D80).
    # Every turnaround measure filters its own interval column explicitly.
    for m in _measures():
        if m["kind"] != "turnaround":
            continue
        interval = cast(str, m["baseline_column"])[4:]
        column = f"fact_result[{interval}_minutes]"
        dax = " ".join(cast(str, m["dax"]).split())
        assert f"FILTER(fact_result, NOT ISBLANK({column}))" in dax


def test_exception_measures_are_present() -> None:
    names = {cast(str, m["name"]) for m in _measures() if m["kind"] == "exception"}
    assert {"Exception Count", "Result Count", "Exception Rate"} <= names


def test_measure_names_are_unique() -> None:
    names = [cast(str, m["name"]) for m in _measures()]
    assert len(names) == len(set(names))


def test_comparison_tolerance_is_declared_and_positive() -> None:
    tolerance = cast(float, _registry()["comparison_tolerance"])
    assert tolerance > 0
