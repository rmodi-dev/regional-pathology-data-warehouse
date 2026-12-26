"""Contract tests for the dbt project. Assertions target structure, not prose."""

from __future__ import annotations

import importlib.util
import re
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import cast

import yaml
from alembic.config import Config
from alembic.script import ScriptDirectory

import rpdw.migrations
from rpdw import sla, synth
from rpdw.models import Base

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
MIGRATIONS = Path(rpdw.migrations.__file__).resolve().parent


def _load(path: Path) -> dict[str, object]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return cast(dict[str, object], loaded)


def _raw_tables() -> dict[str, tuple[str, ...]]:
    # The raw contract is declared by the revision that creates the payload tables,
    # not necessarily by the head. Walk newest-first and take the latest declaration.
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


def _project() -> dict[str, object]:
    return _load(DBT / "dbt_project.yml")


def _core_schema() -> dict[str, object]:
    # dbt discovers properties from every YAML file in the model path, not only
    # schema.yml, so the contract must see the same set the tool does (D88).
    models: list[object] = []
    unit_tests: list[object] = []
    for path in sorted((DBT / "models" / "core").glob("*.yml")):
        loaded = _load(path)
        models.extend(cast(list[object], loaded.get("models", [])))
        unit_tests.extend(cast(list[object], loaded.get("unit_tests", [])))
    return {"models": models, "unit_tests": unit_tests}


def _core_models() -> list[dict[str, object]]:
    models = _core_schema()["models"]
    assert isinstance(models, list)
    return [cast(dict[str, object], model) for model in cast(list[object], models)]


def _script(name: str) -> ModuleType:
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"rpdw_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fact_intervals() -> set[str]:
    # The fact carries both the measured interval and its target ceiling, so the
    # interval stems are the _minutes columns that are not _target_minutes (D93).
    return {
        column.name.removesuffix("_minutes")
        for column in Base.metadata.tables["core.fact_result"].columns
        if column.name.endswith("_minutes") and not column.name.endswith("_target_minutes")
    }


def test_project_pins_profile_paths_and_dbt_version() -> None:
    project = _project()
    assert project["name"] == "rpdw"
    assert project["profile"] == "rpdw"
    assert project["model-paths"] == ["models"]
    assert project["macro-paths"] == ["macros"]
    assert project["test-paths"] == ["tests"]
    assert project["require-dbt-version"] == [">=1.12.0", "<1.13.0"]


def test_staging_and_core_schema_config_is_exact() -> None:
    models = _project()["models"]
    assert isinstance(models, dict)
    rpdw = cast(dict[str, object], models)["rpdw"]
    assert isinstance(rpdw, dict)
    staging = cast(dict[str, object], rpdw)["staging"]
    core = cast(dict[str, object], rpdw)["core"]
    assert isinstance(staging, dict) and isinstance(core, dict)
    assert staging["+schema"] == "staging"
    assert staging["+materialized"] == "view"
    assert core["+schema"] == "core"
    assert core["+materialized"] == "table"
    assert core["+as_columnstore"] is False


def test_core_model_inventory_matches_the_read_mappings() -> None:
    expected = {table.name for table in Base.metadata.tables.values()}
    found = {path.stem for path in (DBT / "models" / "core").glob("*.sql")}
    assert found == expected


def test_staging_model_inventory_matches_the_raw_contract() -> None:
    expected = {f"stg_{table}" for table in _raw_tables()}
    found = {path.stem for path in (DBT / "models" / "staging").glob("*.sql")}
    assert found == expected


def test_every_model_file_is_declared_in_its_folder_properties() -> None:
    # dbt materialises from the .sql file, but the build gate's inventory derives
    # from the properties files. A file without a declaration passes the .sql
    # contracts and fails the build gate; pin the two together so the mismatch
    # fails here, on Windows, in seconds rather than after a SQL Server run (D96).
    for folder in ("staging", "dqa", "core"):
        path = DBT / "models" / folder
        declared: set[str] = set()
        for properties in sorted(path.glob("*.yml")):
            loaded = _load(properties)
            declared |= {
                str(cast(dict[str, object], model)["name"])
                for model in cast(list[object], loaded.get("models", []))
            }
        assert declared == {sql.stem for sql in path.glob("*.sql")}, folder


def test_sources_declare_the_raw_contract_plus_landing_batch() -> None:
    sources = _load(DBT / "models" / "sources.yml")["sources"]
    assert isinstance(sources, list)
    raw = cast(dict[str, object], cast(list[object], sources)[0])
    assert raw["name"] == "raw"
    assert raw["schema"] == "raw"
    tables = raw["tables"]
    assert isinstance(tables, list)
    names = {cast(dict[str, object], table)["name"] for table in cast(list[object], tables)}
    assert names == set(_raw_tables()) | {"landing_batch"}


def test_scd2_and_fact_models_use_explicit_merge() -> None:
    for model, key in (
        ("dim_site", "site_sk"),
        ("dim_test_panel", "panel_sk"),
        ("fact_result", "result_sk"),
    ):
        sql = (DBT / "models" / "core" / f"{model}.sql").read_text(encoding="utf-8")
        config = re.search(r"{{\s*config\((.*?)\)\s*}}", sql, re.S)
        assert config is not None, model
        block = config.group(1)
        assert "materialized='incremental'" in block
        assert "incremental_strategy='merge'" in block
        assert f"unique_key='{key}'" in block
        assert "merge_update_columns=" in block


def test_schema_name_override_returns_custom_schema_verbatim() -> None:
    macro = (DBT / "macros" / "generate_schema_name.sql").read_text(encoding="utf-8")
    assert "macro sqlserver__generate_schema_name(custom_schema_name, node)" in macro
    assert "custom_schema_name | trim" in macro
    assert "target.schema" in macro


def test_profiles_example_is_env_driven_and_secret_free() -> None:
    text = (DBT / "profiles.example.yml").read_text(encoding="utf-8")
    profile = _load(DBT / "profiles.example.yml")
    rpdw = profile["rpdw"]
    assert isinstance(rpdw, dict)
    outputs = cast(dict[str, object], rpdw)["outputs"]
    assert isinstance(outputs, dict)
    dev = cast(dict[str, object], outputs)["dev"]
    assert isinstance(dev, dict)
    target = cast(dict[str, object], dev)
    assert target["type"] == "sqlserver"
    assert target["schema"] == "dbo"
    assert "env_var('MSSQL_SA_PASSWORD'" in str(target["password"])
    assert "env_var('RPDW_DBT_DATABASE'" in str(target["database"])
    assert "password: sa" not in text


def test_gitignore_covers_dbt_local_artifacts() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for entry in (
        "dbt/profiles.yml",
        "dbt/target/",
        "dbt/logs/",
        "dbt/dbt_packages/",
        "dbt/.user.yml",
    ):
        assert entry in ignored


def test_every_core_model_has_an_inline_unit_test() -> None:
    unit_tests = _core_schema()["unit_tests"]
    assert isinstance(unit_tests, list)
    covered = {cast(dict[str, object], test)["model"] for test in cast(list[object], unit_tests)}
    expected = {table.name for table in Base.metadata.tables.values()}
    assert covered == expected
    for test in cast(list[object], unit_tests):
        entry = cast(dict[str, object], test)
        expect = cast(dict[str, object], entry["expect"])
        assert expect["rows"], entry["name"]


def test_generated_dictionary_artifacts_match_their_generator() -> None:
    generator = _script("emit_data_dictionary")
    render_sql = cast(Callable[[], str], getattr(generator, "render_sql"))
    render_fixture = cast(Callable[[], str], getattr(generator, "render_fixture"))
    core = DBT / "models" / "core"
    assert (core / "dim_data_dictionary.sql").read_text(encoding="utf-8") == render_sql()
    assert (core / "dictionary_unit_test.yml").read_text(encoding="utf-8") == render_fixture()


def test_dictionary_rows_cover_every_mapped_column() -> None:
    generator = _script("emit_data_dictionary")
    rows = cast(
        Callable[[], list[tuple[str, str, str, int, str, int]]],
        getattr(generator, "dictionary_rows"),
    )()
    assert {(row[0], row[2]) for row in rows} == {
        (table.name, column.name)
        for table in Base.metadata.tables.values()
        for column in table.columns
    }


def test_generated_sla_artifacts_match_their_generator() -> None:
    generator = _script("emit_sla_targets")
    render_sql = cast(Callable[[], str], getattr(generator, "render_sql"))
    render_fixture = cast(Callable[[], str], getattr(generator, "render_fixture"))
    core = DBT / "models" / "core"
    assert (core / "dim_sla_target.sql").read_text(encoding="utf-8") == render_sql()
    assert (core / "sla_target_unit_test.yml").read_text(encoding="utf-8") == render_fixture()


def test_sla_targets_cover_every_panel_and_interval() -> None:
    generator = _script("emit_sla_targets")
    rows = cast(Callable[[], list[tuple[str, str, int]]], getattr(generator, "target_rows"))()
    panels = {panel.panel_code for panel in synth.PANEL_VERSIONS}
    intervals = _fact_intervals()
    assert {(row[0], row[1]) for row in rows} == {
        (panel, interval) for panel in panels for interval in intervals
    }
    assert all(row[2] > 0 for row in rows)


def test_generated_site_role_artifacts_match_their_generator() -> None:
    generator = _script("emit_site_roles")
    render_sql = cast(Callable[[], str], getattr(generator, "render_sql"))
    render_fixture = cast(Callable[[], str], getattr(generator, "render_fixture"))
    core = DBT / "models" / "core"
    assert (core / "dim_site_role.sql").read_text(encoding="utf-8") == render_sql()
    assert (core / "site_role_unit_test.yml").read_text(encoding="utf-8") == render_fixture()


def test_site_roles_cover_every_site_and_match_the_routing_policy() -> None:
    generator = _script("emit_site_roles")
    rows = cast(Callable[[], list[tuple[str, str]]], getattr(generator, "role_rows"))()
    expected = {
        (site.site_code, "hub" if site.site_code in synth.HUB_SITES else "spoke")
        for site in synth.SITE_VERSIONS
    }
    assert set(rows) == expected
    assert len(rows) == len(expected)


def test_fact_result_joins_a_target_for_every_policy_interval() -> None:
    sql = (DBT / "models" / "core" / "fact_result.sql").read_text(encoding="utf-8")
    joined = set(re.findall(r"interval_name = '([a-z_]+)'", sql))
    assert joined == {target.interval_name for target in sla.TARGETS}
    assert joined == _fact_intervals()


def test_every_artifact_generator_is_registered() -> None:
    # A generator owns rendered dbt artifacts. An evidence emitter queries the
    # warehouse instead, so it must not be swept into a secret-free regeneration.
    # The property is structural, and anchored so a docstring example cannot trip it.
    declared = cast(tuple[str, ...], getattr(_script("regenerate"), "GENERATORS"))
    found: set[str] = set()
    for path in (ROOT / "scripts").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        if re.search(r"^def render_sql\(", source, re.M) and re.search(
            r"^def render_fixture\(", source, re.M
        ):
            found.add(path.stem)
    assert set(declared) == found


def test_fact_declares_relationships_and_the_grain_singular_test_exists() -> None:
    fact = next(model for model in _core_models() if model["name"] == "fact_result")
    columns = fact["columns"]
    assert isinstance(columns, list)
    related: set[str] = set()
    for column in cast(list[object], columns):
        entry = cast(dict[str, object], column)
        for test in cast(list[object], entry.get("data_tests", [])):
            if isinstance(test, dict) and "relationships" in cast(dict[str, object], test):
                related.add(str(entry["name"]))
    assert related == {
        "site_sk",
        "panel_sk",
        "test_sk",
        "specimen_type_sk",
        "received_date_sk",
        "batch_id",
    }
    assert (DBT / "tests" / "fact_result_grain_unique.sql").is_file()
    assert (DBT / "tests" / "bridge_panel_test_grain_unique.sql").is_file()


def test_staging_excludes_quarantined_source_rows() -> None:
    # Exclusion is by source row id, so a duplicate's clean representative survives.
    for model, relation in (("stg_result", "result"), ("stg_specimen", "specimen")):
        sql = (DBT / "models" / "staging" / f"{model}.sql").read_text(encoding="utf-8")
        assert "source('audit', 'quarantine')" in sql, model
        assert "NOT EXISTS" in sql, model
        assert f"q.source_relation = '{relation}'" in sql, model
        assert "q.source_row_id" in sql, model
