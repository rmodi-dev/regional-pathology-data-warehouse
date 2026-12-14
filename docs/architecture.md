# Architecture

This document is the design of record; component detail grows with the stages that deliver it. The topology is designed, not discovered.

## Context and containers

```mermaid
flowchart LR
    subgraph win["Windows host (authoring)"]
        pbi["Power BI Desktop (.pbip / .pbix)"]
        ssh["ssh -N -L 1433:127.0.0.1:1433"]
    end
    subgraph mesh["Tailscale mesh (WireGuard, private)"]
        link["encrypted overlay"]
    end
    subgraph vm["Ubuntu 24.04 VM (Hyper-V or cloud)"]
        subgraph compose["Docker Compose — published ports bind 127.0.0.1 only"]
            mssql["SQL Server 2022 Express :1433 (loopback)"]
            mon["Monitoring profile (stage 12)"]
        end
        etl["Python ETL + dbt-sqlserver + GX (uv, Python 3.12)"]
    end
    pbi --> ssh --> link --> mssql
    etl --> mssql
```

## Trust boundaries

The only trust boundary crossed by an authoring client is the mesh: SSH (ed25519 keys) over WireGuard, terminating at the VM's loopback. No TDS port is published to any public interface; the Compose bind is the control because Docker-published ports bypass host firewalls. Cloud demos add an NSG/security group that admits no public 1433 inbound. Secrets (SA password, Tailscale auth key) are prompted at runtime and never enter the repository.

## Data flow

Synthetic generator → raw landing (batch manifest, file hashes) → staging (dbt views, typed and deduplicated) → core star schema (dbt tables, MERGE-idempotent) → Power BI Import-mode semantic model. DQA evaluates staging; failing rows are quarantined with rule, severity and batch attribution — never dropped — and clean rows proceed. Every write boundary is re-runnable with zero delta.

## Authoring path

Power BI Desktop reaches the warehouse only through the SSH local-port-forward over the mesh (ADR 0005). The `.pbip` folder is the committed source; the compiled `.pbix` is a Release artifact (ADR 0004). The full reachability matrix lives in [infra/README.md](../infra/README.md).
