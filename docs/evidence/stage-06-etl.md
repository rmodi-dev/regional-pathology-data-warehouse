# Stage 6 — ETL landing evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Windows gates

```text
$ uv run pyright
0 errors, 0 warnings, 0 informations

$ uv run pytest tests/unit
collected 68 items
68 passed in 3.49s
```

The production-import smoke is observed in CI on the same commit (hygiene step 12, `success`).

## Integration suite (VM, real SQL Server)

```text
$ uv run pytest tests/integration -m integration
collected 10 items
tests/integration/test_dbt_build.py ..                     [ 20%]
tests/integration/test_etl_landing.py ...                  [ 50%]
tests/integration/test_migrations.py ..                    [ 70%]
tests/integration/test_sql_connection.py ...               [100%]
10 passed in 90.82s (0:01:30)

$ uv run pytest tests/integration/test_etl_landing.py -m integration -v
tests/integration/test_etl_landing.py::test_load_lands_batches_payload_and_attributed_audit PASSED
tests/integration/test_etl_landing.py::test_double_run_is_zero_delta PASSED
tests/integration/test_etl_landing.py::test_audit_outside_run_is_null_in_the_database PASSED
3 passed in 33.40s
```

## What the zero-delta gate actually compares

`test_double_run_is_zero_delta` snapshots `COUNT(*)` and `CHECKSUM_AGG(BINARY_CHECKSUM(*))` for `raw.landing_batch`, every raw payload table and every core table, then loads and builds a second time and asserts the snapshot is unchanged. The comparison is asserted by the test rather than printed; the counts and checksums are read from the database, never from a response payload.

`audit.event` is append-only by design and is excluded from the comparison. The test asserts it grows by exactly one row per landed table, so the exclusion is itself a checked contract rather than a convenience.

## Attribution

Landing writes one audit row per table under a run-scoped context. The test asserts `account` equals `SUSER_SNAME()` and `client_address` equals `CONNECTIONPROPERTY('client_net_address')` for every row written inside the run. A separate test writes an audit row **outside** any run and asserts its `client_address` is `NULL`, comparing by an `event_id` ceiling rather than by timestamp, so the fixture's own rows cannot be swept into the assertion.

## CI observation

[#38](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50477627662) on commit `e9da3818`: hygiene `success`, integration `success`. Integration steps all green: Install Microsoft ODBC Driver 18; Generate a single-use SA password; Start ephemeral SQL Server; Wait for SQL Server to accept connections; Integration suite; Stop ephemeral SQL Server.

## Known limitation carried forward

Defect-mode batches stay opt-in until the quarantine path exists. The raw `MERGE` assumes unique natural keys per batch, and the generator's `duplicate_result` class deliberately violates that, so defect reconciliation is sequenced after stage 7 rather than forced through a path that cannot yet represent it.
