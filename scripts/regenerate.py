"""Regenerate every derived artifact in one command. All data is synthetic.

Each generator owns the files it renders. This entry point exists so a gate cannot
omit one: a script that defines render_sql and render_fixture must be registered
here, and a contract test asserts it. Evidence emitters that query the warehouse
are deliberately not generators. Nothing here connects to a database or needs a
secret.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
GENERATORS: tuple[str, ...] = ("emit_data_dictionary", "emit_sla_targets", "emit_site_roles")


def _main_of(name: str) -> Callable[[], int]:
    path = SCRIPTS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"rpdw_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(Callable[[], int], getattr(module, "main"))


def main() -> int:
    for name in GENERATORS:
        status = _main_of(name)()
        if status != 0:
            return status
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
