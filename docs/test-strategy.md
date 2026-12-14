# Test Strategy

## Pyramid

Unit tests run anywhere (Windows dev box, CI) with no external services. Integration tests run only against a real SQL Server — on the VM or in CI's ephemeral container — never a SQLite stand-in, because T-SQL semantics are the thing under test. Manual gates cover what only a human can verify: Power BI authoring over the forward, bring-up consoles, drill outputs. Each layer's evidence is committed, not paraphrased.

## Isolation rules

Integration fixtures own their rows: assertions compare rows added by id, never by timestamp sweeps that catch a fixture's own data. The null-for-non-run audit contract is its own test (D9). Every test that can run in a sandbox does; when a sandbox is unavailable for a step, that is stated explicitly rather than implied.

## Counted predictions

Before delivery, each commit predicts its delta — `+N unit, +M integration` — against the last observed counts, counting test functions plus parametrised cases explicitly. After the gate, observed counts are recorded in the ledger. Totals are never guessed; unknown counts are stated as unknown.

## Evidence policy

CI run numbers are observed from the pushed commit, never predicted. Bring-ups, drills, deployments and demo gates produce transcripts committed to `docs/evidence/`. Release artifacts carry SHA256 hashes in the ledger. No claim in the README exists without a backing artifact or test.
