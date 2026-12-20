# Regional Pathology Data Warehouse and Power BI Suite

[![ci-cd](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/workflows/ci-cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

A star-schema data warehouse on SQL Server 2022 Express, loaded by a Python + dbt-sqlserver ETL from synthetic multi-site pathology data, with a Power BI suite tracking turnaround times and data-quality exceptions across sites, specimen types and test panels. The platform is reproducible on a laptop at zero cloud spend, and every claim below is backed by a committed artifact.

**All data in this repository is synthetic.** There is no real patient data and no PHI anywhere. Every data-facing surface repeats this declaration, and no performance or throughput figure appears without a captured artifact in [docs/evidence/](docs/evidence/README.md).

## What this project demonstrates

| Discipline | What is exercised | Where to look |
| --- | --- | --- |
| Data engineering | Medallion landing with idempotent write boundaries, deterministic surrogate keys, batch lineage | [star-schema-design](docs/star-schema-design.md), [dbt project](dbt/README.md), [implementation plan](docs/implementation-plan.md) |
| Data analytics | Declared fact grain, conformed dimensions, SCD2 history, turnaround measure contracts | [star-schema-design](docs/star-schema-design.md) |
| Software engineering | SQLAlchemy 2.0 typed mappings, Alembic migrations with a tested upgrade/downgrade round-trip, strict type checking | [src/rpdw/](src/rpdw/), [test strategy](docs/test-strategy.md) |
| Cybersecurity | Loopback-only TDS, SSH-forward access over a private mesh, per-run masked CI secrets, private vulnerability reporting | [architecture](docs/architecture.md), [ADR 0005](docs/adr/0005-remote-access-ssh-forward-tailscale.md), [SECURITY.md](SECURITY.md) |
| Infrastructure as code | One cloud-init bootstrap driving both Hyper-V scripts and a Terraform module | [infra/](infra/README.md) |
| IT project management | Gated stages, counted test predictions, an amendments log and a per-stage evidence ledger | [implementation plan](docs/implementation-plan.md), [evidence ledger](docs/evidence/README.md) |
| Data quality | DAMA-tagged rules with severities and a quarantine-not-drop policy | [ADR 0003](docs/adr/0003-dqa-framework-great-expectations.md) |

## Architecture

A Linux VM hosts the SQL Server Express container, the ETL, dbt and the DQA layer. Power BI Desktop on a Windows host reaches the warehouse through an SSH local-port-forward over a Tailscale mesh. No TDS port is ever exposed to a public interface.

```mermaid
flowchart LR
    subgraph win["Windows host - authoring"]
        pbi["Power BI Desktop<br/>.pbip project"]
        fwd["ssh -N -L 1433:127.0.0.1:1433"]
    end
    subgraph mesh["Tailscale mesh - WireGuard, private"]
        overlay["encrypted overlay"]
    end
    subgraph vm["Ubuntu 26.04 LTS VM - Hyper-V or cloud"]
        subgraph compose["Docker Compose - published ports bind 127.0.0.1 only"]
            mssql["SQL Server 2022 Express :1433"]
        end
        etl["Python ETL + dbt-sqlserver + DQA"]
    end
    pbi --> fwd --> overlay --> mssql
    etl --> mssql
```

Docker-published ports bypass host firewalls, so the `127.0.0.1` bind — not the firewall — is the control that keeps TDS off every public interface. The full container and trust-boundary description is in [docs/architecture.md](docs/architecture.md).

## Data flow

```mermaid
flowchart LR
    gen["Synthetic generator<br/>seeded, multi-site"] --> raw["raw landing<br/>batch manifest + content hash"]
    raw --> stg["staging<br/>typed, deduplicated"]
    stg --> dqa{"DQA rules"}
    dqa -->|pass| core["core star schema"]
    dqa -->|fail| q["quarantine - never dropped"]
    core --> bi["Power BI Import-mode model"]
    q --> bi
```

Every write boundary is re-runnable with zero delta, and that property is tested rather than asserted: the ETL stage runs twice and reconciles counts and checksums.

## The star schema

One row per specimen-test result line, with conformed dimensions and a bridge that resolves panel membership without fanning out the fact.

```mermaid
erDiagram
    DIM_REGION ||--o{ DIM_SITE : "classifies"
    DIM_SITE ||--o{ FACT_RESULT : "received at"
    DIM_TEST_PANEL ||--o{ FACT_RESULT : "ordered as"
    DIM_TEST ||--o{ FACT_RESULT : "measured by"
    DIM_SPECIMEN_TYPE ||--o{ FACT_RESULT : "collected as"
    DIM_DATE ||--o{ FACT_RESULT : "received on"
    DIM_TEST_PANEL ||--o{ BRIDGE_PANEL_TEST : "contains"
    DIM_TEST ||--o{ BRIDGE_PANEL_TEST : "member of"
```

Grain decisions, slowly-changing strategy, the key scheme and the ownership boundary are documented in [docs/star-schema-design.md](docs/star-schema-design.md).

## Security posture

```mermaid
flowchart TB
    subgraph untrusted["Public internet"]
        attacker["any host"]
    end
    subgraph trusted["Private mesh - authenticated devices only"]
        host["Windows authoring host"]
        guest["Warehouse VM"]
    end
    attacker -. "no inbound path to TDS" .- guest
    host -->|"SSH forward over WireGuard"| guest
    guest --> loop["127.0.0.1:1433 only"]
```

- TDS is published to loopback inside Compose and reached remotely only through the SSH forward.
- CI generates a single-use SA password per run, masks it with `::add-mask::`, and stores no database secret in the repository.
- Provisioning prompts for every secret and machine-specific value; seeds and transcripts are gitignored by location.
- Vulnerabilities are reported privately through GitHub's advisory workflow — see [SECURITY.md](SECURITY.md).

## Engineering discipline

Work is delivered in gated stages. Each stage predicts its test-count delta before delivery, reconciles it against observed output, and commits its evidence transcript in the same stage. Nothing is claimed before it is observed, and known defects are recorded with cause and fix status rather than hidden.

| Gate | What it proves |
| --- | --- |
| `ruff format` / `ruff check` / `pyright --strict` | Style and types are clean before anything runs |
| Unit suite | Contracts on markup, schema, grain and configuration hold without a database |
| Integration suite on a real SQL Server | Migrations round-trip and the connection path works; never a SQLite stand-in |
| CI with an ephemeral SQL Server | The same suite passes on a clean runner with a per-run secret |
| Manual gates | Bring-up, drills and dashboard behaviour are confirmed by observed output |

The [evidence ledger](docs/evidence/README.md) indexes every closed stage by commit, observed CI run and transcript. Decisions with alternatives are recorded as [ADRs](docs/adr/) in Nygard format.

## Delivery status

Stages 0–8 are closed with committed evidence: repository hygiene, VM provisioning, the SQL Server connection path, the Alembic baseline, the dbt star-schema build, the synthetic generator, the idempotent ETL landing, the DQA quarantine layer, and the turnaround intervals with their exception fact. Later stages — the Power BI suite, the release artifacts, the backup/restore drill, monitoring and packaging — are specified in the plan and are not claimed here until their evidence exists.

| Evidence | What it captures |
| --- | --- |
| [stage-00-gates.md](docs/evidence/stage-00-gates.md) | Toolchain versions and the first hygiene gates |
| [stage-01-bringup.md](docs/evidence/stage-01-bringup.md) | VM bring-up and the platform gate |
| [stage-02-connection.md](docs/evidence/stage-02-connection.md) | Engine identity, the SSH-forward proof and the CI integration gate |
| [stage-03-migrations.md](docs/evidence/stage-03-migrations.md) | Database creation, derived migration head and the round-trip |
| [stage-04-dbt.md](docs/evidence/stage-04-dbt.md) | The dbt build gate, observed counts and the defects the gates caught |
| [stage-05-synthetic.md](docs/evidence/stage-05-synthetic.md) | Determinism, the defect manifest and the cross-version reconciliation |
| [stage-06-etl.md](docs/evidence/stage-06-etl.md) | Idempotent landing, attributed audit and the double-run zero-delta gate |
| [stage-07-dqa.md](docs/evidence/stage-07-dqa.md) | DAMA-tagged rules, quarantine reconciliation, exclusion and remediation |
| [stage-08-turnaround.md](docs/evidence/stage-08-turnaround.md) | Turnaround intervals, the exception fact and the SQL percentile baseline |

The authoritative stage table and current position live in [docs/implementation-plan.md](docs/implementation-plan.md).

## Reproduce it

Python 3.12 with [uv](https://docs.astral.sh/uv/); `uv.lock` is the dependency source of truth.

```bash
git clone https://github.com/rmodi-dev/regional-pathology-data-warehouse.git
cd regional-pathology-data-warehouse
uv sync
uv run ruff format --check . && uv run ruff check . && uv run pyright
uv run pytest tests/unit
```

The integration suite needs a real SQL Server. Bring up the platform and the container using [infra/README.md](infra/README.md) and [docs/runbook.md](docs/runbook.md), then:

```bash
cp .env.example .env      # set a strong MSSQL_SA_PASSWORD; .env is gitignored
docker compose up -d
uv run python scripts/ensure_database.py
uv run alembic upgrade head
cp dbt/profiles.example.yml dbt/profiles.yml
set -a; . ./.env; set +a
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run pytest tests/integration -m integration
```

The dbt layer builds the staging views and the core star; the profile and gate detail are in [dbt/README.md](dbt/README.md). From a Windows host, reach the warehouse for Power BI with `ssh -N -L 1433:127.0.0.1:1433 <vm>` over the tailnet and connect to `127.0.0.1,1433`.

## Repository map

| Path | Contents |
| --- | --- |
| `src/rpdw/` | Connection helpers, read mappings and the Alembic environment |
| `dbt/` | The dbt-sqlserver project: sources, staging views, core star, schema and unit tests |
| `scripts/` | Idempotent operational scripts and the tidy gate |
| `tests/unit/`, `tests/integration/` | Contract tests and the real-server suite |
| `infra/` | Shared cloud-init bootstrap, Hyper-V scripts, Terraform module |
| `docs/adr/` | Architecture decision records |
| `docs/evidence/` | Per-stage transcripts and the ledger |
| `compose.yaml` | The warehouse stack; loopback-only published ports |

## Documentation index

[Requirements](docs/requirements.md) · [Architecture](docs/architecture.md) · [Star schema](docs/star-schema-design.md) · [dbt project](dbt/README.md) · [Implementation plan](docs/implementation-plan.md) · [Test strategy](docs/test-strategy.md) · [Runbook](docs/runbook.md) · [Infrastructure](infra/README.md) · [Evidence ledger](docs/evidence/README.md) · [Security](SECURITY.md)

## Licence

MIT — see [LICENSE](LICENSE).
