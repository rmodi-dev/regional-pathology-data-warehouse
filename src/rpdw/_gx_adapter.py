"""Thin Great Expectations adapter. All data is synthetic.

ADR 0003 confines GX API churn to one module; this is it. GX's public surface is
partially typed: get_context's overload set carries unknown parameter annotations
and several factories return unbound generics. A cast at the call site cannot remove
that, because the unknown lives in the accessed member's own signature. The
unknown-family diagnostics are therefore disabled for this file only. The adapter's
own signature is fully typed, so every caller is checked strictly (D62).
"""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportUnknownParameterType=false

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import cast

import great_expectations as gx
from great_expectations.expectations.core.unexpected_rows_expectation import (
    UnexpectedRowsExpectation,
)

from rpdw.db import host_port

DRIVER = "ODBC Driver 18 for SQL Server"


def failing_rows(
    database: str, by_relation: Mapping[str, Mapping[str, str]]
) -> dict[str, list[dict[str, object]]]:
    """Run one validation definition per rule and return every failing row.

    ``by_relation`` maps a DQA surface name to {rule name: failing-row query}. One
    definition per rule means each result maps to a known rule without reading back
    GX's query attribute. get_unexpected_rows() has no 200-row cap, which is what
    makes quarantine complete.
    """
    host, port = host_port()
    password = os.environ.get("MSSQL_SA_PASSWORD")
    if not password:
        raise RuntimeError("MSSQL_SA_PASSWORD is not set; set it in the environment or .env")
    context = gx.get_context(mode="ephemeral")
    data_source = context.data_sources.add_sql_server(
        name="rpdw",
        host=host,
        database=database,
        schema="staging",
        port=port,
        encrypt="Mandatory",
        trust_server_certificate=True,
        driver=DRIVER,
        authentication="SQL Server",
        username="sa",
        password=password,
    )
    found: dict[str, list[dict[str, object]]] = {}
    for relation, queries in by_relation.items():
        asset = data_source.add_table_asset(name=f"dqa_{relation}", table_name=f"dqa_{relation}")
        batch_definition = asset.add_batch_definition_whole_table(name=f"dqa_{relation}_all")
        for name, query in queries.items():
            suite = context.suites.add(gx.core.expectation_suite.ExpectationSuite(name=name))
            suite.add_expectation(
                UnexpectedRowsExpectation(unexpected_rows_query=query, description=name)
            )
            definition = context.validation_definitions.add(
                gx.core.validation_definition.ValidationDefinition(
                    name=name, data=batch_definition, suite=suite
                )
            )
            result = definition.run()
            rows: list[dict[str, object]] = []
            for evr in result.results:
                if evr.success:
                    continue
                expectation = evr.expectation
                if not isinstance(expectation, UnexpectedRowsExpectation):
                    continue
                for row in definition.get_unexpected_rows(
                    expectation, batch_parameters=result.batch_parameters
                ):
                    rows.append(cast(dict[str, object], row))
            found[name] = rows
    return found
