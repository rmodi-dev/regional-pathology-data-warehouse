
# Stage 4 — dbt Star-Schema Build Evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Versions observed

`uv sync` resolved and the VM gate ran with `dbt-core==1.12.8`, `dbt-sqlserver==1.12.3`, Python 3.12.16. The adapter pairing (1.12.x ↔ dbt-core 1.12.x) was read from the adapter README before pinning; `uv.lock` is the source of truth.

## Migration head (VM)

```text
$ uv run python scripts/ensure_database.py
database exists: rpdw

$ uv run alembic current
0002_raw_payload (head)
```

Revision `0002_raw_payload` adds the eight raw payload tables (D41); the expected head is derived from `ScriptDirectory`, never a literal.

## dbt connection gate (VM)

```text
$ uv run dbt debug --project-dir dbt --profiles-dir dbt
Connection:
  driver: ODBC Driver 18 for SQL Server
  server: 127.0.0.1
  port: 1433
  database: rpdw
  schema: dbo
  UID: sa
  authentication: sql
  backend: pyodbc
  encrypt: True
  trust_cert: True
  Connection test: [OK connection ok]
All checks passed!
```

## dbt build gate (VM)

```text
$ uv run dbt build --project-dir dbt --profiles-dir dbt
Found 16 models, 70 data tests, 9 sources, 584 macros, 9 unit tests
...
Finished running 3 incremental models, 5 table models, 70 data tests, 9 unit tests, 8 view models in 0 hours 0 minutes and 22.64 seconds (22.64s).
Completed successfully
Done. PASS=95 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=95
```

16 models = 8 staging views + 5 tables + 3 incremental (the explicit SCD2 merges on `dim_site`/`dim_test_panel` and the merge-idempotent `fact_result`). 79 tests = 62 schema + 8 singular + 9 unit; 16 + 79 = 95 nodes, all PASS. The raw layer is empty until the generator lands in stage 5, so the star builds empty and the data tests pass vacuously; `dim_date` builds its generated calendar spine (2024-01-01 → 2030-12-31) and its spine/weekday tests pass on real rows. The nine inline fuxtures prove the SCD2 interval closure, bridge version routing and fact join routing without data.

## Integration suite (VM, real SQL Server)

```text
$ uv run pytest tests/integration -m integration
collected 7 items
tests/integration/test_dbt_build.py ..                                   [ 28%]
tests/integration/test_migrations.py ..                                  [ 57%]
tests/integration/test_sql_connection.py ...                             [100%]
7 passed in 129.57s (0:02:09)
```

The two dbt tests run `dbt build` on a scratch database they create and drop, assert the eight core tables and eight staging views exist, and reconcile a double-run to zero delta (counts + checksums). On the empty raw layer the zero-delta is trivially satisfied; the mechanism is what is tested here, and stage 6 makes it meaningful with data.

## Windows and VM unit gates

```text
$ uv run pyright
0 errors, 0 warnings, 0 informations

$ uv run pytest tests/unit          # Windows
collected 42 items
42 passed

$ uv run pytest tests/unit          # VM, after the .env isolation fix
collected 42 items
42 passed in 2.67s
```

## CI observation (GitHub API)

- [#26](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50320168480) on `f9b1723` (4A): hygiene `success`, integration `success`.
- [#27](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50351099031) on `c35a1c3` (4B): hygiene `success`, integration `failure` at "Integration suite" — the dbt entry-point defect below.
- [#28](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50359135753) on `348e674` (entry-point fix): hygiene `success`, integration `success`.
- [#29](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50447221891) on `a42dfb3` (.env isolation fix): hygiene `success`, integration `success`.

## Count reconciliation (predicted → observed)

| Suite       | Last observed (stage 3) | Predicted delta                      | Observed (stage 4)           |
| ----------- | ----------------------- | ------------------------------------ | ---------------------------- |
| Unit        | 24                      | +6 (4A) +12 (4B)                     | 42                           |
| Integration | 5                       | +2 (4B)                              | 7                            |
| dbt models  | —                      | 16                                   | 16                           |
| dbt tests   | —                      | 79 (62 schema + 8 singular + 9 unit) | 79 (PASS=95 incl. 16 models) |

## Defects found by the gates and fixed

1. **dbt entry-point (CI #27).** The integration test invoked `python -m dbt`, but dbt-core 1.12.8 ships no `dbt/__main__.py` (console entry point is `dbt.cli.main:cli`), so both dbt tests failed at the subprocess call. Fixed in `348e674` by invoking `cli()` directly, exactly as the installed `dbt` script does. Verified: CI #28 integration success; VM build 95/95.
2. **`.env` isolation (VM gate).** `test_missing_password_is_rejected_before_connecting` deleted the env var but not the `.env` fallback; on the provisioned VM `_load_dotenv()` re-supplied the password, so `connect()` reached the driver instead of raising. A pre-existing stage-2 test-isolation defect, exposed by running the unit suite on a host with `.env`. Fixed in `a42dfb3` by disabling the `.env` fallback in the test. Verified in the sandbox (original did not raise and reached `pyodbc.connect`; fixed raised `RuntimeError` before connecting) and by VM unit 42; CI #29 success.

## Ownership boundary exercised

Alembic owns the `raw`/`staging`/`core`/`audit` schemas, the eight raw payload tables and the landing/audit tables; dbt owns every staging and core relation (D7). The SQLAlchemy models are read mappings and emit no DDL; `target_metadata` stays `None` (D36). The exact-schema macro override writes dbt relations into the Alembic-created `staging`/`core` schemas, never `dbo_staging`.
