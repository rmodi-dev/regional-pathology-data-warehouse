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

## Interface estate

Package 4 landed the topology and the message log. Eight instruments — one haematology analyser on ASTM and one clinical chemistry analyser on HL7v2 per site — and sixteen channels, an outbound and an inbound for each. Models, endpoints and ports are declared synthetic and imply no real vendor or registered assignment.

At the reference configuration the generator emits **8613** messages, and `raw.interface_message`, `staging.stg_interface_message` and `core.fact_interface_message` each hold 8613. The volume reconciles: 1994 orders (2000 specimens less the six whose site is unknown) plus 6619 uploads (6649 result lines less thirty). The thirty are the ten lines whose resulted timestamp does not parse and the twenty belonging to the six unknown-site specimens. Both skips are deliberate.

Acknowledgements land as the protocol's own token and are normalised only in core. Observed: `AA` 5608, `ACK` 2631, `AE` 118, `AR` 89, `NAK` 96, empty 71. Normalised: ACCEPT 8239, ERROR 118, REJECT 89, FAILURE 96, TIMEOUT 71, and no UNKNOWN. Accepted is 95.66% against a declared 0.955 and unanswered 0.82% against a declared 0.01. `NAK` maps to FAILURE rather than to ERROR or REJECT because ASTM does not distinguish them at this layer. Exactly one message has a NULL `site_sk`: it was sent before the first site version existed, the same edge the referral fact records.

The batch manifest is superseded again by these two packages: defect-mode totals observed at **17557 rows and 1221138 bytes** across twelve tables, against the stage-5 record of 8687 rows and 533753 bytes. The defect manifest and the percentile baseline are unchanged throughout, because every interface stream is generated from its own seeded RNG after defect injection.

## Open item carried forward

The interface control described in D102 and D103 — a result line with no accepted upload — is **not yet computable**: the message carries no specimen or test reference. D104 records the correction and folds the reference columns and the control into the DOM-1 commit, so the manifest is regenerated once rather than twice. It is deferred with a reason, not dropped.
