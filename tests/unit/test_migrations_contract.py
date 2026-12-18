"""Contract checks for the Alembic baseline: shipping location and revision graph."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

import rpdw.migrations

MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent


def _script_directory() -> ScriptDirectory:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    return ScriptDirectory.from_config(cfg)


def test_migrations_ship_inside_the_package() -> None:
    # The wheel must carry the migrations; stage 13 asserts the same invariant.
    assert MIGRATIONS.parent.name == "rpdw"
    assert (MIGRATIONS / "env.py").is_file()
    assert (MIGRATIONS / "script.py.mako").is_file()


def test_baseline_is_the_only_revision_and_has_no_parent() -> None:
    directory = _script_directory()
    revisions = list(directory.walk_revisions())
    assert len(revisions) == 1
    assert revisions[0].down_revision is None
    assert directory.get_current_head() == revisions[0].revision
