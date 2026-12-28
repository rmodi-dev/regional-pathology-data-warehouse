# Laboratory domain constraints

This document is the authority for the synthetic model's clinical semantics. The generator must satisfy it, a contract test pins it, and a DQA rule enforces it at runtime. All data is synthetic; this is a deliberately simplified model of laboratory practice, not a clinical reference.

## Specimen vocabulary and anticoagulant convention

| Code | Name | Convention in this model |
| --- | --- | --- |
| SER | Serum | Plain or gel-barrier tube, fully clotted and centrifuged |
| PLA | Plasma | **Lithium-heparin plasma by convention.** EDTA and citrate plasma are not modelled as separate types in v1 of the vocabulary |
| WB | Whole Blood | K2/K3 EDTA whole blood, uncentrifuged |
| UR | Urine | Random (spot) urine |

The single `PLA` type is a documented simplification. It matters: potassium on EDTA plasma is invalid because K-EDTA contamination falsely elevates it, and EDTA interferes with some creatinine methods. By fixing `PLA` to lithium heparin, the model stays truthful without multiplying the vocabulary. Splitting plasma by anticoagulant is a possible later enhancement, not a v1 claim.

## Panel to specimen-type validity

| Panel | Members | Valid specimen types | Why |
| --- | --- | --- | --- |
| FBC | HB, PLT, WBC | WB only | Cell counts require intact cells in EDTA whole blood. Serum and plasma contain no cells; urine is not a haematology specimen |
| EUC | CRE, K, NA | SER, PLA | Central-laboratory chemistry runs on serum or heparin plasma. Whole-blood electrolytes belong to blood-gas/point-of-care analysers, a different device and order. Urinary electrolytes are a separate order |
| BMP | GLU, K, NA (v2 adds CRE, CRP) | SER, PLA | As EUC. Glucose ideally uses fluoride-oxalate when transport is delayed, to inhibit glycolysis; that tube detail is not modelled in v1 |

`UR` is a valid vocabulary member with no panel that uses it in v1. A dimension may carry unused members; adding a urinary panel is a later enhancement.

## Interval semantics

`received_at_utc` is specimen-level; `resulted_at_utc`, `authorised_at_utc` and `reported_at_utc` are result-level and nullable while a line is incomplete. The three intervals are receipt-to-result, receipt-to-authorise and result-to-report. A negative interval is a data-quality failure and is routed to DQA, never clamped. An interval is NULL when either endpoint is NULL, and percentile aggregates must exclude those NULLs rather than treat them as zero.

## ISO 15189 framing

The DQA page maps data-quality controls to ISO 15189 **process themes** — pre-examination/specimen handling, examination/result validity, post-examination/reporting, nonconforming work, and control of data and information. It is a **control mapping**, never a claim of compliance or accreditation. Specific clause numbers are cited only after verification against the standard's text; until then the mapping names themes, not clause identifiers.

## Deviation register

| ID | Deviation | Cause | Status |
| --- | --- | --- | --- |
| DOM-1 | Specimen type was assigned independently of panel, producing invalid pairs (FBC on serum/plasma/urine; EUC/BMP on whole blood or urine) | `synth.py` drew `rng.choice(type_codes)` over the whole vocabulary | **Fixed.** The draw is now `rng.choice(valid_specimen_types(panel))`, a contract test proves clean generation respects the matrix, and `invalid_specimen_for_panel` quarantines six injected violations. The manifest, the determinism hashes and the percentile baseline are regenerated as v2 addenda; the baseline capture follows in R4 |
