# ADR 0003 — DQA framework: Great Expectations; Soda rejected

Status: Accepted
Date: 2026-12-14

## Context

The quarantine-not-drop policy needs programmatic failed-row capture on SQL Server, at zero cost, with open-source tooling. Soda Core v4's LICENSE at HEAD is Elastic License 2.0 — source-available, not open source — and its Diagnostics Warehouse, the feature that persists failed rows into the warehouse, is Enterprise-gated (<https://docs.soda.io/soda-documentation/understand/diagnostics-warehouse> directs enablement through sales). Legacy Soda v3 is Apache-2.0 but in maintenance mode. Both facts verified 2026-12-14 against <https://github.com/sodadata/soda-core>.

## Decision

Use Great Expectations 1.25.x: Apache-2.0, Python 3.12 supported (<https://pypi.org/project/great-expectations/>), with a first-class SQL Server data source exposing encrypt, trust_server_certificate and driver parameters (<https://docs.greatexpectations.io/docs/core/connect_to_data/sql_data/>). GX runs fully locally; our code writes unexpected rows from validation results into our own quarantine schema. dbt schema tests remain the structural layer; GX owns content-level rules tagged to DAMA dimensions with severities.

## Consequences

The dependency footprint is heavier than Soda's and is locked in `uv.lock`. GX API churn is bounded by a thin internal adapter module, and because the quarantine mechanics are ours and framework-agnostic, a future swap is cheap. No cloud component exists anywhere in the DQA path.
