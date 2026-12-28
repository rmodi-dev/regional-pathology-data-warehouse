"""DQA rules and quarantine routing. All data is synthetic.

The registry below is the single source of truth for rule identity, DAMA dimension,
severity and predicate. Each rule becomes one Great Expectations expectation over a
dbt-owned DQA surface, so there is no parallel definition of a rule. GX is confined
to rpdw._gx_adapter (ADR 0003); this module imports none of it and relaxes no check.
Failing rows are written to audit.quarantine with their payload: quarantine-not-drop.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import cast

from rpdw import audit
from rpdw._gx_adapter import failing_rows
from rpdw.db import WAREHOUSE_DATABASE, connection
from rpdw.domain import PANEL_SPECIMEN_TYPES

DAMA_DIMENSIONS = frozenset({"completeness", "validity", "accuracy", "uniqueness", "consistency"})
SEVERITY = "critical"


@dataclass(frozen=True)
class Rule:
    """One DQA rule: its identity, DAMA tag, grain and failing-row predicate."""

    name: str
    dama_dimension: str
    relation: str
    predicate: str


def _invalid_specimen_for_panel() -> str:
    """Generate the predicate from the declared matrix, so SQL cannot drift from it.

    Over-length codes are a separate class and are excluded here, so each failing row
    is counted once against the class that explains it.
    """
    clauses: list[str] = []
    for panel, allowed in sorted(PANEL_SPECIMEN_TYPES.items()):
        permitted = ", ".join(f"'{code}'" for code in allowed)
        clauses.append(f"(panel_code = '{panel}' AND specimen_type_code NOT IN ({permitted}))")
    return f"specimen_type_code_length <= 20 AND ({' OR '.join(clauses)})"


RULES: tuple[Rule, ...] = (
    Rule(
        "missing_test_code",
        "completeness",
        "result",
        "test_code IS NULL OR test_code = ''",
    ),
    Rule(
        "invalid_timestamp",
        "validity",
        "result",
        "resulted_at_unparseable = 1",
    ),
    Rule(
        "negative_turnaround",
        "accuracy",
        "result",
        "resulted_at_utc IS NOT NULL AND received_at_utc IS NOT NULL "
        "AND resulted_at_utc < received_at_utc",
    ),
    Rule(
        "negative_receipt_to_authorise",
        "accuracy",
        "result",
        "authorised_at_utc IS NOT NULL AND received_at_utc IS NOT NULL "
        "AND authorised_at_utc < received_at_utc",
    ),
    Rule(
        "negative_result_to_report",
        "accuracy",
        "result",
        "reported_at_utc IS NOT NULL AND resulted_at_utc IS NOT NULL "
        "AND reported_at_utc < resulted_at_utc",
    ),
    Rule(
        "duplicate_result",
        "uniqueness",
        "result",
        "key_ordinal > 1",
    ),
    Rule(
        "unknown_site",
        "consistency",
        "specimen",
        "site_code NOT IN (SELECT site_code FROM raw.site)",
    ),
    Rule(
        "over_length_code",
        "validity",
        "specimen",
        "specimen_type_code_length > 20",
    ),
    Rule(
        "invalid_specimen_for_panel",
        "validity",
        "specimen",
        _invalid_specimen_for_panel(),
    ),
)

RELATIONS: tuple[str, ...] = ("result", "specimen")


def query_for(rule: Rule) -> str:
    """The failing-row query for a rule. {batch} is GX's own substitution token.

    Kept pure and separately testable so the rule contract can be pinned without
    importing GX or reaching a database.
    """
    return f"SELECT * FROM {{batch}} WHERE {rule.predicate}"


def run(*, database: str = WAREHOUSE_DATABASE) -> dict[str, int]:
    """Evaluate every rule and refresh quarantine; return per-rule failing-row counts.

    Quarantine is refreshed for the evaluated relations rather than appended to, so a
    remediated row leaves quarantine on the next run. The source rows are never dropped.
    """
    by_relation = {
        relation: {rule.name: query_for(rule) for rule in RULES if rule.relation == relation}
        for relation in RELATIONS
    }
    failing = failing_rows(database, by_relation)
    counts = {rule.name: len(failing.get(rule.name, [])) for rule in RULES}
    with connection(database=database, autocommit=False) as conn:
        identity = conn.execute(
            "SELECT SUSER_SNAME(), CONNECTIONPROPERTY('client_net_address')"
        ).fetchone()
        assert identity is not None
        with audit.run_context(cast(str | None, identity[1])):
            conn.execute("DELETE FROM audit.quarantine WHERE source_relation IN (?, ?)", *RELATIONS)
            for rule in RULES:
                for row in failing.get(rule.name, []):
                    conn.execute(
                        "INSERT INTO audit.quarantine "
                        "(rule_name, dama_dimension, severity, source_relation, source_row_id, "
                        "batch_id, specimen_id, test_code, payload) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            rule.name,
                            rule.dama_dimension,
                            SEVERITY,
                            rule.relation,
                            int(str(row["source_row_id"])),
                            int(str(row["batch_id"])),
                            str(row["specimen_id"]),
                            str(row["test_code"]) if "test_code" in row else None,
                            json.dumps(row, default=str, sort_keys=True),
                        ),
                    )
            audit.write_audit(
                conn,
                account=str(identity[0]),
                action="dqa.run",
                detail=f"quarantined {sum(counts.values())} rows across {len(RULES)} rules",
            )
        conn.commit()
    return counts
