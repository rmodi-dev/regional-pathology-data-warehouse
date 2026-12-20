# Stage 8 — turnaround intervals and exception fact evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## What stage 8 added

Three interval columns persisted on `core.fact_result` — `receipt_to_result_minutes`, `receipt_to_authorise_minutes`, `result_to_report_minutes` — computed with `DATEDIFF(MINUTE, …)` and NULL when either endpoint is NULL. `core.fact_dqa_exception` is an append-only incremental keyed on `(rule_name, source_relation, source_row_id)`, so a first detection survives quarantine's refresh and a remediated row persists. The DQA registry extended to all three intervals (`negative_receipt_to_authorise`, `negative_result_to_report`); `dqa_result` gained the `authorised_at_utc`/`reported_at_utc` columns those rules read.

## DQA reconciliation (VM, working warehouse)

```text
$ uv run python -c "from rpdw import dqa; print(dqa.run())"
{'missing_test_code': 12, 'invalid_timestamp': 10, 'negative_turnaround': 8, 'negative_receipt_to_authorise': 0, 'negative_result_to_report': 0, 'duplicate_result': 9, 'unknown_site': 6, 'over_length_code': 5}
```

The six generator classes reconcile to the committed manifest (12+10+8+9+6+5 = 50). The two extension rules find zero rows on the reference seed — the prediction the gate tested, now observed. The manifest total stays 50.

## SQL percentile baseline (VM, working warehouse)

```text
$ uv run python scripts/emit_turnaround_percentiles.py
| site_code | p50_receipt_to_result | p90_receipt_to_result | p50_receipt_to_authorise | p90_receipt_to_authorise | p50_result_to_report | p90_result_to_report |
| --- | --- | --- | --- | --- | --- | --- |
| SITE-N1 | 132.0 | 220.0 | 194.0 | 284.5 | 153.0 | 237.0 |
| SITE-N2 | 141.0 | 221.0 | 201.0 | 292.70000000000005 | 153.0 | 237.0 |
| SITE-S1 | 140.0 | 222.0 | 201.0 | 293.0 | 152.0 | 236.0 |
| SITE-S2 | 139.0 | 221.0 | 197.0 | 293.0 | 155.0 | 241.0 |
```

This table is the contract baseline stage 9's DAX measures must match. Values are `PERCENTILE_CONT` interpolated floats recorded verbatim; the `SITE-N2` p90 receipt-to-authorise tail (`292.70000000000005`) is IEEE-754 representation, not a rounding choice. Stage 9 compares DAX against these values with an explicit tolerance (or a fixed rounding applied to both sides), never exact string equality.

## Working-warehouse rebuild finding

The percentile gate first failed with `Invalid column name 'receipt_to_result_minutes'`: the working `rpdw` database held a `core.fact_result` materialized before stage 8, and an incremental model under the default `on_schema_change` does not add columns to an existing table. The integration suite did not catch this because it builds fresh scratch databases (CTAS creates the full schema). Remediation was a full refresh of the working warehouse, which reproduces identical deterministic keys with zero drift; the runbook now documents the rule that a core projection change requires a full refresh. No model or script defect — the code was green on every fresh build.

## Unit and integration gates

```text
$ uv run pytest tests/unit          # Windows and VM
collected 77 items
77 passed

$ uv run pytest tests/integration -m integration    # VM, real SQL Server
collected 17 items
17 passed
```

## CI observation (GitHub API)

- [#47](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50597574420) on `6651c6d`: hygiene `success`, integration `success`.

## Count reconciliation (predicted → observed)

| Suite | Stage 7 | Predicted delta | Observed (stage 8) |
| --- | --- | --- | --- |
| Unit | 75 | +2 | 77 |
| Integration | 17 | 0 | 17 |
