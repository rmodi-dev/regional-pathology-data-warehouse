# Data Quality Rules

Every rule is declared once in `src/rpdw/dqa.py` and evaluated as a Great Expectations `UnexpectedRowsExpectation` (ADR 0003). A unit test pins this table to the registry, so the document cannot drift from the code. All data is synthetic.

## Policy

Failing rows are **quarantined, never dropped**. Each failing source row is written to `audit.quarantine` with its rule, DAMA dimension, severity, batch, natural key and full payload, so any exception is explainable and recoverable. Quarantine is refreshed for the evaluated relations on each run, so a remediated row leaves quarantine on the next run; the underlying source rows are never deleted.

## Rules

| Rule | DAMA dimension | Severity | Grain | Failing condition |
| --- | --- | --- | --- | --- |
| missing_test_code | completeness | critical | result | test_code IS NULL OR test_code = '' |
| invalid_timestamp | validity | critical | result | resulted_at_unparseable = 1 |
| negative_turnaround | accuracy | critical | result | resulted_at_utc IS NOT NULL AND received_at_utc IS NOT NULL AND resulted_at_utc < received_at_utc |
| negative_receipt_to_authorise | accuracy | critical | result | authorised_at_utc IS NOT NULL AND received_at_utc IS NOT NULL AND authorised_at_utc < received_at_utc |
| negative_result_to_report | accuracy | critical | result | reported_at_utc IS NOT NULL AND resulted_at_utc IS NOT NULL AND reported_at_utc < resulted_at_utc |
| duplicate_result | uniqueness | critical | result | key_ordinal > 1 |
| unknown_site | consistency | critical | specimen | site_code NOT IN (SELECT site_code FROM raw.site) |
| over_length_code | validity | critical | specimen | specimen_type_code_length > 20 |
| invalid_specimen_for_panel | validity | critical | specimen | specimen_type_code_length <= 20 AND ((panel_code = 'BMP' AND specimen_type_code NOT IN ('PLA', 'SER')) OR (panel_code = 'EUC' AND specimen_type_code NOT IN ('PLA', 'SER')) OR (panel_code = 'FBC' AND specimen_type_code NOT IN ('WB'))) |

## Evaluation surfaces

Rules run over dbt-owned views in the `staging` schema, built from `raw` **before** staging's casts and deduplication. `stg_specimen` casts codes to `NVARCHAR(20)`, which would truncate an over-length code, and `stg_result` keeps one row per business key, which would hide a duplicate. Evaluating those views would hide the very defects the rules exist to find.

`dqa_result` is result-grain; `dqa_specimen` is specimen-grain. The split keeps quarantine counts one-to-one with the generator's defect manifest: a specimen-level defect quarantines one specimen row, not one row per result line.

## Reconciliation

Quarantine counts are reconciled against `docs/evidence/stage-05-expected-defects.json`. Any excess is a finding to investigate, not a number to adjust. The registry is a superset of the generator's injected classes: the two extra interval rules (`negative_receipt_to_authorise`, `negative_result_to_report`) are predicted to find zero rows on the reference seed, and the integration gate tests that prediction rather than assuming it.

## Exclusion and reprocess

Staging excludes quarantined **source rows**, matched on `(source_relation, source_row_id)`. Excluding by row rather than by business key is deliberate: for a duplicate, the surplus row is held and the clean representative still reaches core.

The DQA surfaces read raw directly and are not filtered, so every row is re-evaluated on each run. When a source row is remediated it stops failing, leaves quarantine on the next evaluation, and returns to staging on the next build. The operational sequence is therefore build, evaluate, build.
