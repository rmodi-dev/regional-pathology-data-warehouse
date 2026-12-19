# dbt Transformation Layer

All data is synthetic; no PHI anywhere. This project owns every relation in `staging` and `core` (D7). Alembic owns the schemas, the raw payload tables and the audit tables; the SQLAlchemy models in `src/rpdw/models.py` are read mappings and never emit DDL (D36).

## Layout

| Path | Contents |
| --- | --- |
| `dbt_project.yml` | Project config, exact-schema routing, calendar-spine vars |
| `profiles.example.yml` | Env-driven connection template; copy to `profiles.yml` (gitignored) |
| `models/sources.yml` | Sources on `raw`, including the `landing_batch` manifest |
| `models/staging/` | Eight views: typed casts, deterministic deduplication |
| `models/core/` | The eight star relations, schema tests and inline unit tests |
| `macros/` | Exact-schema override and the SHA-256 surrogate-key macro |
| `tests/` | Singular invariants: grain, SCD2 closure, spine completeness |

## Profile setup

```bash
cp dbt/profiles.example.yml dbt/profiles.yml
set -a; . ./.env; set +a        # exports MSSQL_SA_PASSWORD for dbt
```

The profile reads `MSSQL_HOST`, `MSSQL_PORT`, `MSSQL_SA_PASSWORD` and `RPDW_DBT_DATABASE` from the environment. The empty password default lets `dbt parse` run without a secret; `debug`, `compile` and `build` need the real value. `trust_cert: true` is the development-only posture for the container's self-signed certificate (ADR 0005), matching `rpdw.db`.

## Gates

```bash
uv run dbt parse   --project-dir dbt --profiles-dir dbt   # no connection needed
uv run dbt debug   --project-dir dbt --profiles-dir dbt   # connection contract
uv run dbt compile --project-dir dbt --profiles-dir dbt
uv run dbt build   --project-dir dbt --profiles-dir dbt   # unit tests, models, tests
```

`dbt build` runs the nine unit tests before the models, then the 62 declared schema tests and eight singular tests. The integration suite (`tests/integration/test_dbt_build.py`) runs the same build twice on a scratch database and reconciles counts and checksums to zero delta.

## Modelling decisions

- **SCD2 without snapshots (D37).** `dim_site` and `dim_test_panel` derive version intervals with `LEAD` over the landed history, then merge on the version-specific SHA-256 key. `merge_update_columns` closes prior versions (`valid_to`, `is_current`) and corrects attributes; `valid_from` and the natural code are immutable. A re-run reproduces identical rows because the keys and intervals are deterministic.
- **Fact idempotency.** `fact_result` merges on `result_sk = SHA256(specimen_id|test_code)` and, once the table exists, processes only rows whose specimen or result batch exceeds the landed watermark (`MAX(batch_id)`); the merge upsert keeps re-runs at zero delta.
- **SCD2 join routing.** The fact joins the site and panel version whose interval contains `received_at_utc`, so a historical report reproduces exactly. Inner joins are the clean path; defect routing to quarantine is DQA's job in stage 7.
- **Keys.** Lowercase SHA-256 hex in `CHAR(64)` over the delimited natural key; `dim_date` uses integer `yyyymmdd`. The ISO `valid_from` in the key is style 126 at `DATETIME2` precision.
- **Staging contract.** Latest `batch_id` wins; `raw_row_id` breaks ties deterministically. Timestamps use `TRY_CAST`, so malformed values surface as NULLs for DQA rather than failing the view. Width casts apply the declared contract; over-length inputs are a DQA rule in stage 7.
- **No dbt packages.** Built-in `unique`, `not_null`, `relationships` and `accepted_values` plus singular tests cover every declared invariant; composite grains and SCD2 closure are singular tests.
- **Rowstore (D43).** `as_columnstore: false` at this volume; revisit when the data grows.

## Test inventory

Nine unit tests with inline fixtures cover SCD1 projection, SCD2 interval closure, bridge version routing, the calendar spine (known-truth weekday and month names) and fact join routing including incomplete result lines. Expectations assert subset columns where a deterministic hash would otherwise be hardcoded; key determinism is gated by uniqueness tests and the stage-6 double-run.
