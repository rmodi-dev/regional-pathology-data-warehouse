# Requirements

Each requirement is tagged to the stage that delivers it and the test or artifact that will verify it. Status is honest: a requirement is Pending until its verifying evidence is committed, then the row links the ledger entry.

## Functional

| ID | Requirement | Stage | Verification | Status |
| --- | --- | --- | --- | --- |
| FR-01 | Synthetic generator covering at least three sites, seeded and deterministic, with an expected-defects manifest | 5 | Determinism hash test; committed manifest | Met — [stage-05-synthetic.md](evidence/stage-05-synthetic.md); 4 sites, same-seed byte-identical, 50-defect manifest reconciled |
| FR-02 | Medallion landing raw → staging → core with idempotency at every write boundary | 6 | Double-run zero-delta transcript | Met — [stage-06-etl.md](evidence/stage-06-etl.md); counts and checksums unchanged across a second load and build |
| FR-03 | DQA rules tagged to DAMA dimensions with severities; quarantine-not-drop | 7 | Quarantine counts reconcile to the manifest | Met — stage-07-dqa.md; 50 quarantined rows reconcile per class, exclusion and remediation tested |
| FR-04 | Turnaround facts: receipt-to-result, receipt-to-authorise, result-to-report; exception fact | 8 | Known-truth assertions; SQL percentile artifacts | Met — [stage-08-turnaround.md](evidence/stage-08-turnaround.md); three intervals persisted, exception fact keyed to survive refresh, per-site percentile baseline captured |
| FR-05 | Power BI suite: Overview, Site Comparison, Specimen/Panel drillthrough, DQA Exceptions | 9 | Measure-contract comparison; screenshots | Pending |
| FR-06 | Downloadable compiled .pbix on GitHub Releases | 10, 16 | Release download verified; SHA256 in ledger | Pending |
| FR-07 | Backup/restore drill with reconciliation | 11 | Drill transcript | Pending |
| FR-08 | One shared bootstrap delivered by Hyper-V scripts and a Terraform module | 1 | Bring-up transcript; validate + plan | Met — [stage-01-bringup.md](evidence/stage-01-bringup.md); plan/apply deferred per D28 |

## Non-functional

| ID | Requirement | Stage | Verification | Status |
| --- | --- | --- | --- | --- |
| NFR-01 | TDS loopback-only; remote reach solely via SSH forward over the mesh | 2 | Compose bind; forward-proof transcript | Met — [stage-02-connection.md](evidence/stage-02-connection.md) (VM bind + Windows forward proof) |
| NFR-02 | Secrets and machine-specific values prompted, never committed; CI SA password runtime-generated and masked | 1, 2 | Scripts; CI log | Met — [stage-02-connection.md](evidence/stage-02-connection.md) (masked per-run CI password; `.env` gitignored) |
| NFR-03 | VM specification validated at provision time, fail-fast; Hyper-V defaults to Recommended (D8) | 1 | Validation transcript | Met — [stage-01-bringup.md](evidence/stage-01-bringup.md) (spec-check OK at bring-up) |
| NFR-04 | Monitoring always-on with explicit memory limits and bounded retention | 12 | Compose limits; targets-up transcript | Pending |
| NFR-05 | CI green on every pushed commit; run numbers observed | all | Evidence ledger | In progress |
| NFR-06 | Wheel-contents check as a unit test so a missing asset cannot ship | 13 | Unit test | Pending |
| NFR-07 | Audit rows for security-relevant actions: account, action, client address, detail, UTC timestamp; client address bound per run (D9) | 3, 6 | Schema; attribution test incl. null-for-non-run | Met — [stage-06-etl.md](evidence/stage-06-etl.md); attributed inside a run, NULL outside, compared by id |
| NFR-08 | Repository hygiene: locked dependencies, pre-commit suite, conventional commits | 0 | Pre-commit transcript; CI run | Met — evidence ledger, stage 0 |

## User stories (GUI-first)

As a reviewer, I open the Overview page and see median and 90th-percentile turnaround by site for the selected period, so I can compare service performance at a glance (FR-05). As a reviewer, I drill through from a site's exception rate to the underlying quarantined records and the rules they failed, so I can judge the DQA policy in action (FR-03, FR-05). As an operator, I follow the runbook to restore last night's backup into a scratch database and reconcile row counts, so recovery is proven rather than assumed (FR-07).
