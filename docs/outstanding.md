# Outstanding ledger

Every open commitment, so none can fall off silently. Updated in the same commit as the work that closes a row, and reproduced at each checkpoint. Closed rows move to the evidence ledger at stage 14; this file carries what is still owed.

| ID | Item | Status | Closing commit |
| --- | --- | --- | --- |
| L1 | Design doc: ERD, SCD table and semantic-model diagram cover all sixteen core relations; fact_result carries intervals, targets and breaches | Closed | R1, this commit |
| L2 | Requirements: v2 rows FR-09 to FR-12 and NFR-09; FR-05 re-scoped to 7+2; FR-01 notes the pending manifest change | Closed | R1, this commit |
| L3 | HL7/ASTM reconnect events | Closed | R3b, this commit |
| L4 | LIS-to-middleware-to-warehouse hop | Re-scoped — the hop is the ETL itself, evidenced by fact_refresh and fact_audit_event; a synthetic channel would fabricate an interface that does not exist. Made explicit in lineage and joined in the report | R6/R7 (D108) |
| L5 | DOM-1: generator draws from the matrix, six injected invalid pairs, invalid_specimen_for_panel rule, manifest regenerated 50 to 56 | Closed | R3a, this commit |
| L6 | Message specimen and test reference, then the result-grain missing-upload control | Open | DOM-1 |
| L7 | Percentile baseline v2, DAX re-comparison, fresh screenshots | Open | R4 |
| L8 | ISO 15189 control-to-theme mapping; clause identifiers cited only after verification against the standard | Open | R5 |
| L9 | The seven-visible / two-hidden report: imports, measures, page specs, accessibility, drillthrough and tooltip pages | Open — the goal | R6, sliced |
| L10 | Clean-path stage-5 totals re-captured; the v2 addendum indexed in the evidence ledger | Open | R7 |
| L11 | Per-invocation dbt --target-path, removing the shared target race and enabling later parallelism | Deferred (D100) — needs a verified flag | R8 or later |
| L12 | Stages 10 to 16: .pbix release, backup drill, monitoring, packaging verification, evidence ledger, documentation review, release tag | Open | R8 |
| L13 | Evidence ledger indexes every v2 artifact by commit, run number and hash | Open | R7 |
| L14 | Integration preflight conftest and pytest parallelism | Offered, not accepted — not a commitment | — |

## Sequence

R1 docs truth (this commit) → R3 DOM-1, carrying L3 to L6 so the manifest regenerates once → R4 baseline v2 → R5 ISO mapping → R6 the 7+2 report → R7 stage-9 closure and ledger → R8 stages 10 to 16.

R2 was the disposition of L3 and L4: both are built rather than descoped, and both fold into DOM-1 because they change the message payload that DOM-1 changes anyway.

## Standing rules

Gate order per D15, with the Windows integration run before push for any commit touching dbt models, migrations or the ETL (D96), and no duplicate VM integration run (D99). Pastes are limited to what CI and the repo cannot show. Predicted test deltas are stated before delivery and reconciled against observation. No figure is invented; an unmeasured quantity is reported as unmeasured.
