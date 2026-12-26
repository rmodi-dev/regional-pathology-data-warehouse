# Data model v2 addendum — referral network

All data is synthetic. This is an addendum, not a rewrite: the closed stage-5, stage-7 and stage-8 records stand as written, and this document records what data model v2 changed and what was observed afterwards (D76).

## What changed

Package 3a added a ninth raw payload table, `raw.referral`, carrying spoke-to-hub referral events, and a `stg_referral` view. Package 3b added `core.fact_referral`, which derives transport minutes from the two timestamps, and `core.dim_site_role`, generated from the declared routing policy. The specimen and result streams were not touched: referrals are emitted from a separate seeded stream after defect injection, only for specimens whose landed site is already a hub.

## What therefore holds, and what therefore moved

The committed expected-defects manifest is unchanged, and the DQA evaluation still reconciles to it: 12 missing_test_code, 10 invalid_timestamp, 8 negative_turnaround, 9 duplicate_result, 6 unknown_site, 5 over_length_code, with the two extension interval rules at zero. The stage-8 per-site percentile baseline is unchanged, because the interval columns and the rows behind them are unchanged.

The batch manifest is not unchanged. It gains a ninth file, so the stage-5 row and byte totals are superseded. Observed on the VM at the reference configuration, defect mode: **8920 rows, 551094 bytes**, against the stage-5 record of 8687 rows and 533753 bytes. The clean-path totals are re-captured in the stage-9 closure transcript rather than restated here, so no figure in this addendum is inferred.

## Referral observations

At the reference seed the generator emits **233** referrals. After the operational sequence on the working warehouse, `raw.referral`, `staging.stg_referral` and `core.fact_referral` each hold **233** rows — the landing, the deduplication and the projection lose nothing.

**Exactly one referral has a NULL `referring_site_sk`.** Transport reaches 180 minutes, so a specimen received in the first hours of the observation window was dispatched before any site version existed. This is the edge the model was designed for: both site joins are LEFT, so the row survives with an unresolvable referring version rather than being silently dropped by an inner join or rejected by a NOT NULL constraint. The performing side is never NULL, because referrals only target hubs and receipt is always inside the window. The dbt unit fixture exercises the same edge deterministically.

## Roles

`core.dim_site_role` is generated from `rpdw.synth.HUB_SITES`, the same declaration the generator uses to route referrals, so the dimension and the data cannot disagree. Two hubs and two spokes at the reference configuration. A contract test pins the generated artifacts to the generator and the generator to the policy.
