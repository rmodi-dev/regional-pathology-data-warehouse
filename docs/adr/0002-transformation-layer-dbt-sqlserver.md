# ADR 0002 — Transformation layer: dbt-sqlserver

Status: Accepted
Date: 2026-12-14

## Context

The T-SQL transformation layer needs tests, lineage and generated documentation. Hand-rolled SQL provides none of those; dbt-fabric targets Fabric and Synapse rather than plain SQL Server.

## Decision

Use dbt-sqlserver (<https://github.com/dbt-msft/dbt-sqlserver>), whose version tracks dbt-core in lockstep — 1.12.x with dbt-core 1.12.x — with Python 3.12 officially supported and SQL Server 2022 in the adapter's integration test matrix (verified 2026-12-14). Python loads the raw landing layer; dbt owns staging → core. The ODBC driver version is pinned from the adapter documentation when the connection stage opens, not guessed now.

## Consequences

Adapter and core versions move together in `uv.lock`; an adapter lag behind a new dbt-core release is a pin, not a surprise. Incremental models use T-SQL MERGE semantics on natural keys, which is also the idempotency mechanism at the core boundary. dbt unit tests with inline fixtures let the modelling stage gate before the generator exists.
