"""Contract checks binding the committed Power BI project to its registry and star.

The registry is the contract; the .pbip is what a reviewer opens. These tests stop a
measure drifting between the two, pin the imported tables to the star, hold both
text fixers to the same exclusion of Desktop's generated tree, and pin the page
inventory so an orphaned page folder cannot ship (D85, D94).
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import cast

import yaml

from rpdw.models import Base

ROOT = Path(__file__).resolve().parents[2]
POWERBI = ROOT / "powerbi"
MEASURE = re.compile(r"measure '([^']+)' = (.+)")


def _sole(pattern: str) -> Path:
    matches = sorted(POWERBI.glob(pattern))
    assert len(matches) == 1, pattern
    return matches[0]


def _report() -> Path:
    pointer = _sole("*.pbip")
    data = cast(dict[str, object], json.loads(pointer.read_text(encoding="utf-8")))
    artifacts = cast(list[dict[str, object]], data["artifacts"])
    report = cast(dict[str, object], artifacts[0]["report"])
    return pointer.parent / str(report["path"])


def _tables() -> Path:
    return _sole("*.SemanticModel") / "definition" / "tables"


def _pages() -> Path:
    return _report() / "definition" / "pages"


def _page_metadata() -> dict[str, object]:
    return cast(
        dict[str, object], json.loads((_pages() / "pages.json").read_text(encoding="utf-8"))
    )


def _page_order() -> list[str]:
    return [str(name) for name in cast(list[object], _page_metadata()["pageOrder"])]


def _measures() -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted(_tables().glob("*.tmdl")):
        pairs = cast(list[tuple[str, str]], MEASURE.findall(path.read_text(encoding="utf-8")))
        for name, expression in pairs:
            found[name] = expression
    return found


def _tight(expression: str) -> str:
    return re.sub(r"\s+", "", expression)


def test_pbip_pointer_names_an_existing_report_folder() -> None:
    assert (_report() / "definition.pbir").is_file()
    assert (_sole("*.SemanticModel") / "definition.pbism").is_file()


def test_semantic_model_tables_match_the_declared_import_inventory() -> None:
    # The star grows ahead of the report, so the imported subset is the contract.
    # It must name real dimensions or facts, and it still catches Desktop's
    # auto-date/time tables because those are never declared.
    registry = cast(
        dict[str, object],
        json.loads((POWERBI / "measures.json").read_text(encoding="utf-8")),
    )
    declared = {str(name) for name in cast(list[object], registry["imported_tables"])}
    star = {
        table.name
        for table in Base.metadata.tables.values()
        if table.name.startswith(("dim_", "fact_"))
    }
    assert declared <= star
    assert {path.stem for path in _tables().glob("*.tmdl")} == declared


def test_registry_measures_match_the_committed_model() -> None:
    registry = cast(
        dict[str, object],
        json.loads((POWERBI / "measures.json").read_text(encoding="utf-8")),
    )
    model = _measures()
    for measure in cast(list[dict[str, object]], registry["measures"]):
        name = str(measure["name"])
        assert name in model, name
        assert _tight(model[name]) == _tight(str(measure["dax"])), name


def test_no_diagnostic_measures_shipped() -> None:
    assert not [name for name in _measures() if name.startswith("Diag")]


def test_page_order_matches_the_page_folders_exactly() -> None:
    # An orphaned folder is a page Desktop still renders but the order does not
    # declare; a dangling order entry is a page that cannot open. Both directions.
    order = _page_order()
    assert len(order) == len(set(order))
    folders = {path.name for path in _pages().iterdir() if path.is_dir()}
    assert folders == set(order)
    assert str(_page_metadata()["activePageName"]) in set(order)


def test_every_page_carries_a_definition_and_visual_definitions() -> None:
    for name in _page_order():
        page = _pages() / name
        assert (page / "page.json").is_file(), name
        visuals = page / "visuals"
        assert visuals.is_dir(), name
        for visual in sorted(visuals.iterdir()):
            if visual.is_dir():
                assert (visual / "visual.json").is_file(), visual.name


def test_text_fixers_exclude_the_generated_artifact() -> None:
    config = cast(
        dict[str, object],
        yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")),
    )
    excludes: dict[str, object] = {}
    for repo in cast(list[dict[str, object]], config["repos"]):
        for hook in cast(list[dict[str, object]], repo["hooks"]):
            excludes[str(hook["id"])] = hook.get("exclude")
    generated = [
        _sole("*.pbip").relative_to(ROOT).as_posix(),
        (_report() / "definition" / "report.json").relative_to(ROOT).as_posix(),
        sorted(_tables().glob("*.tmdl"))[0].relative_to(ROOT).as_posix(),
    ]
    for hook_id in ("end-of-file-fixer", "trailing-whitespace"):
        pattern = excludes[hook_id]
        assert isinstance(pattern, str), hook_id
        for path in generated:
            assert re.search(pattern, path), (hook_id, path)
        assert not re.search(pattern, "powerbi/measures.json")
    spec = importlib.util.spec_from_file_location("rpdw_tidy", ROOT / "scripts" / "tidy.py")
    assert spec is not None and spec.loader is not None
    tidy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tidy)
    compiled = cast(re.Pattern[str], getattr(tidy, "GENERATED_PBIP"))
    for path in generated:
        assert compiled.search(path), path
    assert not compiled.search("powerbi/measures.json")
