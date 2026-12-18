# Runbook

Operator-facing procedures. All data is synthetic; no PHI anywhere.

## Stage 2 — SQL Server Express on the VM

The stage-1 VM was provisioned before the ODBC driver was added to the bootstrap, and cloud-init runs once per instance-id. Perform these one-time steps on the VM, then the routine gates.

One-time:

```bash
sudo /usr/local/sbin/rpdw-install-mssql-tools.sh   # installs msodbcsql18 + unixodbc-dev (idempotent)
odbcinst -q -d                                     # expect [ODBC Driver 18 for SQL Server]
```

Routine:

```bash
cd ~/regional-pathology-data-warehouse
cp -n .env.example .env                            # then edit .env and set a strong MSSQL_SA_PASSWORD
docker compose up -d
docker compose ps                                  # wait until mssql is healthy
uv run python scripts/smoke_sql.py
uv run pytest tests/integration -m integration
```

`db.py` loads repo-root `.env` for keys not already exported, so the Python side sees the same SA password Compose uses. An explicit `export MSSQL_SA_PASSWORD=...` always wins.

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `Can't open lib 'ODBC Driver 18 for SQL Server'` | Driver absent on the VM. Run `rpdw-install-mssql-tools.sh` once (cloud-init does not re-run on an existing VM). |
| `MSSQL_SA_PASSWORD is not set` | `.env` missing/empty, or not exported. `cp .env.example .env`, set the password, or export it. |
| Connection refused / timeout | Container not up or not healthy. `docker compose up -d`, then `docker compose ps`. |
| Login failed for user 'sa' | `.env` password differs from the one the container was first started with. The SA password is fixed at first start; align `.env` or recreate the volume. |
| CI integration skipped | Set repo variable `SQL_INTEGRATION_ENABLED=true` to activate the integration job. |
| `HYT00 Login timeout expired` while the container is healthy | ODBC Driver 18 stalls on the hostname `localhost`. Use the explicit IPv4 loopback `127.0.0.1,1433` (the default in `db.py`); the compose port binds IPv4 only. |

## Remote access (Power BI)

From the Windows host: `ssh -N -L 1433:127.0.0.1:1433 <vm>` over the tailnet, then point Power BI at `127.0.0.1,1433`. Prefer the explicit IPv4 literal over `localhost`: Driver 18 was observed to stall on the hostname while the IPv4 address connected immediately. No TDS port is exposed publicly (ADR 0005).

## Stage 3 — warehouse database and migrations

The warehouse lives in its own `rpdw` database. Creating it is a separate idempotent step because `CREATE DATABASE` cannot run inside the transaction Alembic wraps migrations in.

```bash
cd ~/regional-pathology-data-warehouse
uv sync
uv run python scripts/ensure_database.py    # prints "database exists" or "database created"
uv run alembic upgrade head
uv run alembic current                      # expect the baseline revision
uv run pytest tests/integration -m integration
```

Alembic owns the `raw`/`staging`/`core`/`audit` schemas and the landing/audit tables; dbt owns the staging and core relations. The integration round-trip runs on a scratch database it creates and drops, so it never touches the working warehouse.
