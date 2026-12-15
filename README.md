# Regional Pathology Data Warehouse and Power BI Suite

[![ci-cd](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/workflows/ci-cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

A star-schema data warehouse on SQL Server 2022 Express, loaded by a Python + dbt-sqlserver ETL from synthetic multi-site pathology data, with a Power BI suite tracking turnaround times (receipt-to-result, receipt-to-authorise, result-to-report) and data-quality exceptions across sites, specimen types and test panels.

**All data in this repository is synthetic.** There is no real patient data and no PHI anywhere. Every data-facing surface repeats this declaration. No performance or throughput figure appears without a captured artifact in [docs/evidence/](docs/evidence/README.md).

## Topology

A Linux VM hosts the SQL Server Express container, the ETL, dbt and the DQA layer. SQL Server publishes loopback-only inside Docker Compose; the bind — not the host firewall — is the control, because Docker-published ports bypass host firewalls. Power BI Desktop on a Windows host reaches the warehouse through an SSH local-port-forward over a Tailscale mesh. No TDS port is ever exposed to a public interface. The git-friendly `.pbip` project is committed; the compiled `.pbix` ships as a GitHub Release artifact; screenshots live in `docs/evidence/`.

## Repository map

| Path | Contents |
| --- | --- |
| `docs/implementation-plan.md` | Stage table, definition of done, policies, amendments log |
| `docs/adr/` | Architecture decision records (Nygard format) |
| `docs/requirements.md` | Requirements tagged to delivering stage and verifying artifact |
| `docs/architecture.md` | Context, containers, trust boundaries, data flow |
| `docs/test-strategy.md` | Pyramid, isolation rules, counted predictions, evidence policy |
| `docs/evidence/` | Per-stage transcripts and the evidence ledger |
| `infra/` | VM specification, provisioning (Hyper-V and Terraform), shared cloud-init |
| `src/rpdw/` | The ETL and DQA package |
| `compose.yaml` | The warehouse stack; loopback-only published ports |
| `SECURITY.md` | Vulnerability reporting policy |

## Status

The project is delivered in gated stages; the stage table and current position are in [docs/implementation-plan.md](docs/implementation-plan.md), and every closed stage links its observed evidence from the ledger. Reproduction steps arrive with the provisioning and container stages; nothing in this README claims a capability before its evidence exists.

## Development

Python 3.12 with [uv](https://docs.astral.sh/uv/); `uv.lock` is the dependency source of truth. Gates: `uv sync`, then `make gate` (or the individual `uv run` commands in the Makefile). Commits are conventional and pass the full pre-commit suite.

## Security

Vulnerability reporting is private; see [SECURITY.md](SECURITY.md). The runtime posture — loopback-only TDS, SSH-forward access over a private mesh — is documented in [docs/architecture.md](docs/architecture.md) and [infra/README.md](infra/README.md).

## Licence

MIT — see [LICENSE](LICENSE).
