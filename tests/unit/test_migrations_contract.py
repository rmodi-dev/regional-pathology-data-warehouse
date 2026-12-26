"""Contract checks for the Alembic graph: shipping location, lineage, raw contract."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import cast

from alembic.config import Config
from alembic.script import ScriptDirectory

import rpdw.migrations

MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent

EXPECTED_RAW_TABLES = {
    "region",
    "site",
    "specimen_type",
    "test",
    "test_panel",
    "panel_member",
    "specimen",
    "result",
    "referral",
    "instrument",
    "interface_channel",
    "interface_message",
}

RESERVED_COLUMNS = {"raw_row_id", "batch_id", "source_row_ordinal"}


def _script_directory() -> ScriptDirectory:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    return ScriptDirectory.from_config(cfg)


def _head_raw_tables() -> dict[str, tuple[str, ...]]:
    # Derived from the graph: the declaring revision is not necessarily the head.
    for script in _script_directory().walk_revisions():
        spec = importlib.util.spec_from_file_location("rpdw_revision", script.path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        declared = getattr(module, "RAW_TABLES", None)
        if declared is not None:
            return cast(dict[str, tuple[str, ...]], declared)
    raise AssertionError("no revision declares RAW_TABLES")


def test_migrations_ship_inside_the_package() -> None:
    # The wheel must carry the migrations; stage 13 asserts the same invariant.
    assert MIGRATIONS.parent.name == "rpdw"
    assert (MIGRATIONS / "env.py").is_file()
    assert (MIGRATIONS / "script.py.mako").is_file()


def test_revision_graph_is_linear_and_rooted_at_baseline() -> None:
    # Lineage is derived from the graph, never from a literal revision count (D55).
    directory = _script_directory()
    revisions = list(directory.walk_revisions())
    assert revisions
    roots = [r for r in revisions if r.down_revision is None]
    assert len(roots) == 1
    assert roots[0].revision == "0001_baseline"
    by_id = {r.revision: r for r in revisions}
    head = directory.get_current_head()
    assert head is not None
    chain: list[str] = []
    cursor: str | None = head
    while cursor is not None:
        assert cursor not in chain
        chain.append(cursor)
        cursor = cast(str | None, by_id[cursor].down_revision)
    assert len(chain) == len(revisions)
    assert chain[-1] == roots[0].revision


def test_raw_payload_contract_is_exact_and_reserves_operational_columns() -> None:
    raw_tables = _head_raw_tables()
    assert set(raw_tables) == EXPECTED_RAW_TABLES
    for columns in raw_tables.values():
        assert columns
        assert len(columns) == len(set(columns))
        assert not (RESERVED_COLUMNS & set(columns))
