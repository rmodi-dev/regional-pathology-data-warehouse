"""Contract checks for the DQA registry, its documentation and its dbt surfaces."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from rpdw import synth
from rpdw.dqa import DAMA_DIMENSIONS, RELATIONS, RULES, SEVERITY, query_for

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"


def test_registry_covers_generator_defect_classes_and_extensions() -> None:
    # The registry is a superset of the generator's injected defects: it legitimately
    # checks conditions the generator does not inject (the two extra interval rules).
    assert set(synth.DEFECT_COUNTS) <= {rule.name for rule in RULES}
    assert {"negative_receipt_to_authorise", "negative_result_to_report"} <= {
        rule.name for rule in RULES
    }


def test_every_rule_is_tagged_and_critical() -> None:
    for rule in RULES:
        assert rule.dama_dimension in DAMA_DIMENSIONS
        if rule.name in synth.DEFECT_DIMENSIONS:
            assert rule.dama_dimension == synth.DEFECT_DIMENSIONS[rule.name]
        assert rule.relation in RELATIONS
        assert rule.predicate
    for name in ("negative_receipt_to_authorise", "negative_result_to_report"):
        rule = next(r for r in RULES if r.name == name)
        assert rule.dama_dimension == "accuracy"


def test_rule_names_are_unique() -> None:
    names = [rule.name for rule in RULES]
    assert len(names) == len(set(names))


def test_every_rule_becomes_one_query_over_the_batch() -> None:
    for rule in RULES:
        query = query_for(rule)
        assert "{batch}" in query
        assert query.endswith(rule.predicate)


def test_documented_rule_table_matches_the_registry() -> None:
    text = (ROOT / "docs" / "dqa-rules.md").read_text(encoding="utf-8")
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("| ") and not re.match(r"^\|\s*-", line)
    ]
    body = [row for row in rows if row[0] != "Rule"]
    assert {(r[0], r[1], r[2], r[3], r[4]) for r in body} == {
        (rule.name, rule.dama_dimension, SEVERITY, rule.relation, rule.predicate) for rule in RULES
    }


def test_dqa_surfaces_are_declared_views_in_the_staging_schema() -> None:
    project = yaml.safe_load((DBT / "dbt_project.yml").read_text(encoding="utf-8"))
    dqa = project["models"]["rpdw"]["dqa"]
    assert dqa["+schema"] == "staging"
    assert dqa["+materialized"] == "view"
    found = {path.stem for path in (DBT / "models" / "dqa").glob("*.sql")}
    assert found == {f"dqa_{relation}" for relation in RELATIONS}
