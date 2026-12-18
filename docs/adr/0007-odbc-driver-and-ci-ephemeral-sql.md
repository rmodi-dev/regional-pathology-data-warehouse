# ADR 0007 — Stage 2 connection path: ODBC Driver 18 and ephemeral CI SQL Server

Status: Accepted

Date: 2026-12-18

## Context

Power BI Desktop reaches the warehouse over an SSH local-port-forward, but the Python ETL, dbt, and integration tests need a native SQL Server connection. ODBC Driver 18 encrypts by default and can trust the container's self-signed certificate for development (ADR 0005). The VM bootstrap did not install an ODBC driver, and CI had no live SQL Server.

## Decision

The shared cloud-init bootstrap installs `msodbcsql18` and `unixodbc-dev`. CI starts SQL Server as a step, not a service container, so each run generates a single-use SA password, masks it with `::add-mask::`, and passes it through `GITHUB_ENV`. Integration tests connect with ODBC Driver 18 and `TrustServerCertificate=yes` only for the container's self-signed certificate.

## Consequences

The VM, CI, and any Windows host running the pyodbc smoke need ODBC Driver 18. The existing stage-1 VM must run the new install script once or be rebuilt. CI gains a live SQL Server without a stored secret; the integration job remains gated by `SQL_INTEGRATION_ENABLED` until the operator enables it.
