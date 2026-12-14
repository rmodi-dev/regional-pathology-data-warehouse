# ADR 0001 — Warehouse engine: SQL Server 2022 Express over PostgreSQL

Status: Accepted
Date: 2026-12-14

## Context

The reviewers this project addresses — health, education and local-government BI teams in the Adelaide and Darwin market — advertise Power BI with SQL Server. PostgreSQL would be technically sound but off-market. SQL Server Express is free for production use, and the synthetic volume fits comfortably inside its caps.

## Decision

Run `mcr.microsoft.com/mssql/server:2022-latest` with `MSSQL_PID=Express` set explicitly. The image defaults to Developer edition when the PID is unset, and Developer is licensed for non-production use only; Express is the free, production-permitted edition. Starting the container constitutes the one-time `ACCEPT_EULA=Y` legal acknowledgment. Sources: <https://learn.microsoft.com/en-us/sql/linux/configure/environment-variables> and <https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2022> (verified 2026-12-14).

## Consequences

The engine caps each relational database at 10 GB (gauged by monitoring against the cap), the buffer pool at 1,410 MB, and compute at the lesser of one socket or four cores; only x86_64 is supported. Express includes no SQL Server Agent, so scheduled ETL runs from a host systemd timer (D5). Express includes no backup compression, so the restore drill uses uncompressed `BACKUP … WITH CHECKSUM`. PostgreSQL remains a reasonable engine elsewhere; it is simply not the one this market hires for.
