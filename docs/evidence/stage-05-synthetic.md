# Stage 5 — synthetic generator evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Determinism gate

The generator is stdlib-only and deterministic: the same seed reproduces byte-identical files (CSVs + manifest, and the defect report when enabled). The unit suite asserts same-seed byte-identity and different-seed divergence. Default scale (seed 20261218, 2000 specimens):

```text
$ uv run python -m rpdw.synth --seed 20261218 --specimens 2000 --out data/synthetic --defects
seed=20261218 specimens=2000 rows=8687 bytes=533753 defects=on out=data/synthetic
```

Observed identically on Windows (Python 3.12.16) and the VM (Python 3.12.16). The clean path (`defects=False`) is byte-identical to stage 5A: 8678 rows, 533127 bytes, no `defects.json`.

## Cross-version determinism

The committed expected-defects manifest was generated on Python 3.10 (sandbox) and reconciled on Python 3.12 (Windows + VM): `test_defect_report_matches_committed_manifest` passed on both, confirming `random`'s seeded streams and sequence sampling are stable across versions. An independent byte-read of the committed `synth.py` at `e7f9c45` regenerated the manifest byte-identical to the committed file.

## Defect injection (opt-in)

Defect injection is opt-in (`--defects`); the default output is clean so the stage-6 ETL can gate on clean data before DQA exists (stage 7). Six DAMA-tagged classes inject 50 defects on 50 distinct specimens:

| Class | DAMA dimension | Count |
| --- | --- | --- |
| missing_test_code | completeness | 12 |
| invalid_timestamp | validity | 10 |
| negative_turnaround | accuracy | 8 |
| duplicate_result | uniqueness | 9 |
| unknown_site | consistency | 6 |
| over_length_code | validity | 5 |

The committed manifest ([stage-05-expected-defects.json](stage-05-expected-defects.json)) pins the reference configuration; a unit test reconciles the injected defects to it at the CSV level (counts per class match exactly), and stage 7 will reconcile quarantine counts to the same manifest. Negative intervals are routed to DQA in stage 8, never clamped.

## Sites and volume

Four distinct sites (SITE-N1, SITE-N2, SITE-S1, SITE-S2) across two regions — exceeds the three-site minimum. Default scale is ~0.5 MB of CSV, far inside the 10 GB Express cap; the volume guard asserts the default stays under a 512 MB ceiling and stage 12 monitors the loaded database size.

## Unit and integration gates

```text
$ uv run pytest tests/unit          # Windows and VM
collected 56 items
56 passed

$ uv run pytest tests/integration -m integration    # VM, real SQL Server
collected 7 items
7 passed
```

## CI observation (GitHub API)

- [#32](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50453148794) on `0a2cbb0` (5A generator): hygiene `success`, integration `success`.
- [#33](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50459990893) on `e7f9c45` (5B defect injection + manifest): hygiene `success`, integration `success`.

Both commits passed their gates on the first push; the generator was verified in the sandbox before delivery.

## Count reconciliation (predicted → observed)

| Suite | Stage 4 | Predicted delta | Observed (stage 5) |
| --- | --- | --- | --- |
| Unit | 42 | +9 (5A) +5 (5B) | 56 |
| Integration | 7 | 0 | 7 |
