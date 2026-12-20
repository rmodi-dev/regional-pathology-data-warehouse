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
| dbt writes `dbo_staging` instead of `staging` | The exact-schema macro override is missing or shadowed. `dbt/macros/generate_schema_name.sql` must define `sqlserver__generate_schema_name`; the integration suite asserts the exact schemas. |

## Remote access (Power BI)

From the Windows host: `ssh -N -L 1433:127.0.0.1:1433 <vm>` over the tailnet, then point Power BI at `127.0.0.1,1433`. Prefer the explicit IPv4 literal over `localhost`: Driver 18 was observed to stall on the hostname while the IPv4 address connected immediately. No TDS port is exposed publicly (ADR 0005).

## Stage 3 — warehouse database and migrations

The warehouse lives in its own `rpdw` database. Creating it is a separate idempotent step because `CREATE DATABASE` cannot run inside the transaction Alembic wraps migrations in.

```bash
cd ~/regional-pathology-data-warehouse
uv sync
uv run python scripts/ensure_database.py    # prints "database exists" or "database created"
uv run alembic upgrade head
uv run alembic current                      # expect the head revision
uv run pytest tests/integration -m integration
```

Alembic owns the `raw`/`staging`/`core`/`audit` schemas, the raw payload tables and the landing/audit tables; dbt owns the staging and core relations. The integration round-trip runs on a scratch database it creates and drops, so it never touches the working warehouse.

## Stage 4 — dbt transformation layer

The dbt project lives in `dbt/` and reads the raw payload tables created by revision `0002_raw_payload`. With the container healthy and migrations at head:

```bash
cd ~/regional-pathology-data-warehouse
uv sync
uv run python scripts/ensure_database.py
uv run alembic upgrade head
cp -n dbt/profiles.example.yml dbt/profiles.yml
set -a; . ./.env; set +a                    # dbt reads the password from the environment
uv run dbt debug   --project-dir dbt --profiles-dir dbt
uv run dbt parse   --project-dir dbt --profiles-dir dbt
uv run dbt compile --project-dir dbt --profiles-dir dbt
uv run dbt build   --project-dir dbt --profiles-dir dbt
uv run pytest tests/integration -m integration
```

`dbt build` runs the unit tests first, then builds the staging views and core tables, then the schema and singular tests. On the empty raw layer the star builds empty and every test passes vacuously; the inline unit fixtures prove the transformation logic until the generator lands in stage 5. The integration suite additionally runs the build twice on a scratch database and reconciles counts and checksums to zero delta.

On the Windows host, `dbt parse` runs without a connection (copy the example profile first); `compile` and `build` can run against the SSH forward with ODBC Driver 18 installed, or on the VM as above.

## Stage 5 — synthetic generator

The generator is deterministic and stdlib-only; it writes one CSV per raw payload table plus a batch manifest. Output is gitignored (`data/`); the committed expected-defects manifest arrives with the defect-injection layer (5B).

```bash
cd ~/regional-pathology-data-warehouse
uv run python -m rpdw.synth --seed 20261218 --specimens 2000 --out data/synthetic
```

The same seed reproduces byte-identical files (the unit suite asserts this). Default scale is ~0.5 MB of CSV, far inside the 10 GB Express cap; `--specimens` scales the volume and stage 12 monitors the loaded database size. Null completion timestamps are empty CSV cells, which the ETL maps to SQL NULL at load (stage 6).

Defect injection is opt-in (`--defects`); the default output is clean, so the stage-6 ETL can gate on clean data before DQA exists in stage 7. With `--defects`, a deterministic, labelled defect set is injected and a `defects.json` report is written alongside the CSVs:

```bash
uv run python -m rpdw.synth --seed 20261218 --specimens 2000 --out data/synthetic --defects
```

The committed expected-defects manifest ([stage-05-expected-defects.json](evidence/stage-05-expected-defects.json)) pins the reference configuration (seed 20261218, 2000 specimens); a unit test reconciles the injected defects to it, and stage 7 reconciles quarantine counts to the same manifest. Each defect targets a distinct specimen (50 total); the clean path is byte-identical to the no-defect output.

| Class | DAMA dimension | Count |
| --- | --- | --- |
| missing_test_code | completeness | 12 |
| invalid_timestamp | validity | 10 |
| negative_turnaround | accuracy | 8 |
| duplicate_result | uniqueness | 9 |
| unknown_site | consistency | 6 |
| over_length_code | validity | 5 |

Negative intervals are routed to DQA in stage 8, never clamped.

## Stage 6 — ETL landing (raw → staging → core)

Python lands the raw layer; dbt owns the transformation (ADR 0002). Generate a clean batch, land it, then build:

```bash
cd ~/regional-pathology-data-warehouse
uv run python -m rpdw.synth --seed 20261218 --specimens 2000 --out data/synthetic
uv run python -m rpdw.etl --input data/synthetic
uv run dbt build --project-dir dbt --profiles-dir dbt
```

The landing is idempotent: each file becomes one `raw.landing_batch` row keyed by its content hash, and payload rows merge on their natural keys, so re-running the same batch produces zero delta. Every landed table writes one audit row attributed to the run; the account and client address are derived from the connection. `audit.event` is append-only and grows by design — it is excluded from the zero-delta comparison.

Defect-mode batches land like any other batch: raw is keyed by `(batch_id, source_row_ordinal)`, so duplicate business keys are preserved faithfully and a re-run still produces zero delta. Staging deduplicates on the business key, and DQA owns defect routing. The whole batch is one transaction — an abort rolls back and writes an `etl.load.aborted` audit row.

## Stage 7 — data quality and quarantine

Build the DQA surfaces, then evaluate them. Rules are declared in `src/rpdw/dqa.py` and documented in [dqa-rules.md](dqa-rules.md).

```bash
cd ~/regional-pathology-data-warehouse
uv sync
uv run alembic upgrade head
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run python -c "from rpdw import dqa; print(dqa.run())"
```

The printed mapping is the per-rule failing-row count. Reconcile it against `docs/evidence/stage-05-expected-defects.json`; any excess is a finding, not a number to adjust. Inspect the quarantined records with `SELECT rule_name, dama_dimension, specimen_id, payload FROM audit.quarantine ORDER BY rule_name, specimen_id`. Re-running is idempotent: quarantine is refreshed for the evaluated relations, so a remediated row leaves quarantine while the source rows are never deleted.

Staging excludes quarantined source rows, so the operational sequence is build, evaluate, build:

```bash
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run python -c "from rpdw import dqa; print(dqa.run())"
uv run dbt build --project-dir dbt --profiles-dir dbt
```

After remediating source data, re-run the same sequence: the row stops failing, leaves quarantine, and returns to staging.

## Stage 8 — turnaround intervals and the percentile baseline

Stage 8 persists three interval columns on `core.fact_result` and adds `core.fact_dqa_exception`. Because `fact_result` is incremental, a projection change does not alter an existing table under the default `on_schema_change`: rebuild the working warehouse with a full refresh whenever a core model's columns change. The star is small and the keys are deterministic, so a full refresh reproduces identical keys with zero drift.

```bash
cd ~/regional-pathology-data-warehouse
uv run python -m rpdw.synth --seed 20261218 --specimens 2000 --out data/synthetic --defects
uv run python -m rpdw.etl --input data/synthetic
uv run dbt build --full-refresh --project-dir dbt --profiles-dir dbt
uv run python -c "from rpdw import dqa; print(dqa.run())"
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run python scripts/emit_turnaround_percentiles.py
```

The script prints per-site median and p90 for each interval at full precision; that table is the contract baseline Stage 9's DAX must match. It reads the warehouse (`rpdw`), never `master`.

The exception fact carries `site_sk` (the site version at the specimen's receipt, NULL when the site cannot resolve) and `date_sk` (the detection date). It is append-only, so a projection change needs a full refresh like any incremental model — but full-refreshing it rebuilds from the current quarantine, resetting its accumulated history. For the single reference batch that is immaterial; for a long-lived deployment, treat exception history as rebuildable from quarantine rather than as an archive.

## Stage 9 — Power BI suite (operational reference)

The `.pbip` is authored in Power BI Desktop (Windows-only) over the SSH forward; the step-by-step authoring guidance is private to the operator (D70). The committed artifacts are the DAX registry (`powerbi/measures.json`), the semantic-model and page specification (`powerbi/report-spec.md`), the accessibility policy (`powerbi/accessibility.md`), and the `.pbip` project folder.

- Desktop version at authoring: 2.161.851.0 (Store distribution; auto-updates may move it — the evidence records the version actually used).
- The forward must be up during authoring and refresh: `ssh -N -L 1433:127.0.0.1:1433 <operator>@<tailnet-name>`; Power BI connects to `127.0.0.1,1433` in Import mode (ADR 0005).
- Save the `.pbip` to a short repo path (Windows 260-character limit). Desktop uses CRLF — keep Git `autocrlf` handling; any external edits are UTF-8 without BOM.
- The `.pbip` is committed; the compiled `.pbix` ships only as a Release artifact (ADR 0004). `cache.abf` and `localSettings.json` are gitignored.
- DAX measures are matched to the stage-8 SQL percentile baseline with an absolute tolerance of 1e-6 (interpolated floats); the comparison and screenshots are committed to `docs/evidence/`.
