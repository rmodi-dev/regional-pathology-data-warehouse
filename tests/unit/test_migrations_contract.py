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
}
RESERVED_COLUMNS = {"raw_row_id", "batch_id"}


def _script_directory() -> ScriptDirectory:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    return ScriptDirectory.from_config(cfg)


def _head_raw_tables() -> dict[str, tuple[str, ...]]:
    directory = _script_directory()
    head = directory.get_current_head()
    assert head is not None
    script = directory.get_revision(head)
    spec = importlib.util.spec_from_file_location("rpdw_head_revision", script.path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(dict[str, tuple[str, ...]], getattr(module, "RAW_TABLES"))


def test_migrations_ship_inside_the_package() -> None:
    # The wheel must carry the migrations; stage 13 asserts the same invariant.
    assert MIGRATIONS.parent.name == "rpdw"
    assert (MIGRATIONS / "env.py").is_file()
    assert (MIGRATIONS / "script.py.mako").is_file()


def test_revision_graph_is_linear_and_rooted_at_baseline() -> None:
    # The head is derived, never written as a literal; the graph is one line.
    directory = _script_directory()
    revisions = list(directory.walk_revisions())
    assert len(revisions) == 2
    roots = [revision for revision in revisions if revision.down_revision is None]
    assert len(roots) == 1
    head = directory.get_current_head()
    assert head is not None
    head_revision = directory.get_revision(head)
    assert head_revision.down_revision == roots[0].revision
    assert {revision.revision for revision in revisions} == {roots[0].revision, head}


def test_raw_payload_contract_is_exact_and_reserves_operational_columns() -> None:
    raw_tables = _head_raw_tables()
    assert set(raw_tables) == EXPECTED_RAW_TABLES
    for columns in raw_tables.values():
        assert columns
        assert len(columns) == len(set(columns))
        assert not (RESERVED_COLUMNS & set(columns))
