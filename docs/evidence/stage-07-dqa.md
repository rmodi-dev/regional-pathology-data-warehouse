# Stage 7 — Data quality and quarantine evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Rules

Six rules are declared once in `src/rpdw/dqa.py` and evaluated as Great Expectations expectations over dbt-owned surfaces. Each carries a DAMA dimension and a severity; a unit test pins the table in [dqa-rules.md](../dqa-rules.md) to the registry so the document cannot drift from the code.

## Quarantine reconciles to the committed manifest

```text
$ uv run alembic current
0004_quarantine (head)

$ uv run python -c "from rpdw import dqa; print(dqa.run())"
{'missing_test_code': 12, 'invalid_timestamp': 10, 'negative_turnaround': 8, 'duplicate_result': 9, 'unknown_site': 6, 'over_length_code': 5}
```

Those are the per-class counts in `stage-05-expected-defects.json`, totalling 50 defects on 50 distinct specimens. Nothing is dropped: every failing source row is written to `audit.quarantine` with its rule, DAMA dimension, severity, batch, natural key and full payload.

## Clean path

A separate scratch warehouse loaded with a clean batch quarantines nothing, and staging keeps every raw row:

```text
tests/integration/test_dqa_quarantine.py::test_clean_path_quarantines_nothing_and_keeps_every_row PASSED
```

This is the false-positive gate: without it, per-class counts on a defect batch would not prove that clean data survives untouched.

## Exclusion and reprocess

Staging excludes quarantined source rows by `(source_relation, source_row_id)`, so a duplicate's clean representative still reaches core. Remediating the injected missing test codes from the manifest returns exactly those rows to staging on the next build, and restoring the original state returns the counts to the manifest — both asserted, not described.

## Build and suite

```text
$ uv run dbt build --project-dir dbt --profiles-dir dbt
Done. PASS=97 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=97

$ uv run pytest tests/integration -m integration
17 passed in 251.94s (0:04:11)

$ uv run pyright
0 errors, 0 warnings, 0 informations

$ uv run pytest tests/unit
75 passed in 9.48s
```

The build runs twice in the operational sequence — build, evaluate, build — because staging reads quarantine. Both passes reported `PASS=97 WARN=0`.

## CI observations

| Run | Commit | Outcome |
| --- | --- | --- |
| [#41](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50497686670) | 6b0cc97 | hygiene success; integration **failure** |
| [#42](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50513881631) | 23d1ff2c | hygiene and integration success |
| [#43](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50538101867) | 80ba482b | run success |
| [#44](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50539166425) | 94848ad6 | hygiene and integration success |
| [#45](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50541089719) | 6405bcf8 | hygiene and integration success |

## Defects found by the gates and fixed

**Staging view contract derived from one folder.** The integration build test derived its expected view set from `models/staging/schema.yml` alone, while the DQA surfaces materialise into the same schema from `models/dqa/`. Run #41 failed on that assertion. The contract now derives from every folder that targets the schema (D63). The delta had been predicted without reading that test; the read rule is now recorded as D64.

**Raw contract assumed to live at the revision head.** Three helpers read `RAW_TABLES` from the head revision; revision `0004` does not declare it. They now walk the revision graph newest-first for the declaring module (D60), so later revisions cannot break them.

## Open cosmetic item

Scratch-database fixtures drop their database with `SINGLE_USER WITH ROLLBACK IMMEDIATE`. On some runs, SQLAlchemy pool finalisation afterwards emits `08S01 … Error code 0x2746` while resetting a pooled connection to a database that no longer exists. It appears **after** the pytest summary and has never affected a result. The occurrence count tracked the number of scratch databases in the session; the holder is most likely a GX data-source engine, but that has not been established, so no fix has been shipped on a guess.
