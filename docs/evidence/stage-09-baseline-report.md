# Stage 9 baseline — four-page Power BI report

All data is synthetic. This records the working baseline committed before the report is expanded to the seven-visible / two-hidden page architecture. It is a baseline record, not a stage closure: stage 9 remains open.

## Authoring environment and artifact

Power BI Desktop 2.161.851.0 (Store distribution), authored on the Windows host over the SSH forward against the VM warehouse in Import mode. Saved as a Power BI Project: `powerbi/RegionalPathology.pbip` plus `RegionalPathology.Report/` (PBIR enhanced format, `definition/pages/<id>/visuals/<id>`) and `RegionalPathology.SemanticModel/` (TMDL, `definition/tables`). Desktop did not create a `.gitignore` because the repository already has one that ignores `**/.pbi/localSettings.json` and `**/.pbi/cache.abf`; that is the documented behaviour. Neither file is present in the committed artifact.

Pages as built: Overview, Site Comparison, Specimen-Panel (drillthrough target on panel), DQA Exceptions.

## Model hygiene

Auto date/time was on at first save, producing a `DateTableTemplate` and eight `LocalDateTable` tables alongside the conformed `dim_date`. It was disabled for the file and globally before this commit, and the artifacts were removed; a file-list check for `LocalDateTable|DateTableTemplate` returns no matches. The model carries the conformed date dimension only (D81).

## DQA reconciliation (observed)

Exceptions by rule: duplicate_result 9, invalid_timestamp 10, missing_test_code 12, negative_turnaround 8, over_length_code 5, unknown_site 6 — total 50, matching the committed expected-defects manifest. The two extension interval rules return no rows. Exceptions by site: SITE-N1 13, SITE-S1 11, SITE-N2 10, SITE-S2 10, blank 6 — total 50. The blank bucket is the six `unknown_site` exceptions whose site cannot resolve, the designed behaviour of the nullable `site_sk`.

Denominators read from the warehouse and confirmed identical in the report: `core.fact_result` 6575 rows, `core.fact_dqa_exception` 50 rows. 50 / 6575 = 0.7604…%, displayed as 0.76% on the DQA page. A diagnostic card rendered the same ratio as a two-decimal number (0.01); that is a display format, not a data difference.

## DAX versus SQL percentile comparison

Compared against the stage-8 SQL baseline (`stage-08-turnaround.md`), tolerance 1e-6.

| Site | Measure | DAX | SQL baseline | Delta |
| --- | --- | --- | --- | --- |
| SITE-N1 | Receipt to Result Median | 132.00 | 132.0 | 0 |
| SITE-N1 | Receipt to Result P90 | 220.00 | 220.0 | 0 |
| SITE-N1 | Receipt to Authorise Median | 177.00 | 194.0 | -17.0 |
| SITE-N1 | Receipt to Authorise P90 | 280.00 | 284.5 | -4.5 |
| SITE-N1 | Result to Report Median | 137.00 | 153.0 | -16.0 |
| SITE-N1 | Result to Report P90 | 232.00 | 237.0 | -5.0 |
| SITE-N2 | Receipt to Result Median | 141.00 | 141.0 | 0 |
| SITE-N2 | Receipt to Result P90 | 221.00 | 221.0 | 0 |
| SITE-N2 | Receipt to Authorise Median | 182.00 | 201.0 | -19.0 |
| SITE-N2 | Receipt to Authorise P90 | 286.00 | 292.7 | -6.7 |
| SITE-N2 | Result to Report Median | 137.00 | 153.0 | -16.0 |
| SITE-N2 | Result to Report P90 | 232.00 | 237.0 | -5.0 |
| SITE-S1 | Receipt to Result Median | 140.00 | 140.0 | 0 |
| SITE-S1 | Receipt to Result P90 | 222.00 | 222.0 | 0 |
| SITE-S1 | Receipt to Authorise Median | 185.00 | 201.0 | -16.0 |
| SITE-S1 | Receipt to Authorise P90 | 287.00 | 293.0 | -6.0 |
| SITE-S1 | Result to Report Median | 139.00 | 152.0 | -13.0 |
| SITE-S1 | Result to Report P90 | 230.00 | 236.0 | -6.0 |
| SITE-S2 | Receipt to Result Median | 139.00 | 139.0 | 0 |
| SITE-S2 | Receipt to Result P90 | 221.00 | 221.0 | 0 |
| SITE-S2 | Receipt to Authorise Median | 180.00 | 197.0 | -17.0 |
| SITE-S2 | Receipt to Authorise P90 | 285.10 | 293.0 | -7.9 |
| SITE-S2 | Result to Report Median | 141.00 | 155.0 | -14.0 |
| SITE-S2 | Result to Report P90 | 235.10 | 241.0 | -5.9 |

Receipt-to-result matches at every site. The two intervals whose endpoints are nullable do not.

## DAX-1 cause confirmed by measurement

A temporary measure wrapped the iterator in an explicit blank filter and was read beside the existing measure on an unfiltered page:

```dax
PERCENTILEX.INC(
    FILTER ( fact_result, NOT ISBLANK ( fact_result[receipt_to_authorise_minutes] ) ),
    fact_result[receipt_to_authorise_minutes],
    0.5
)
```

| Site | Existing median | Filtered median | SQL baseline | Blank authorise rows |
| --- | --- | --- | --- | --- |
| SITE-N1 | 177.00 | 194.00 | 194.0 | 215 |
| SITE-N2 | 182.00 | 201.00 | 201.0 | 247 |
| SITE-S1 | 185.00 | 201.00 | 201.0 | 237 |
| SITE-S2 | 180.00 | 197.00 | 197.0 | 277 |

The filtered form reproduces the SQL baseline exactly at all four sites. Blank authorise endpoints total 976 of 6575 rows (14.84%), consistent with the generator's 0.15 incomplete fraction. `PERCENTILEX.INC` includes blank rows; SQL `PERCENTILE_CONT` excludes NULLs. Receipt-to-result has no blanks, which is why it matched from the start. The temporary page and measures were deleted and the project saved before this commit.

## Known defects at this baseline

| ID | Defect | Cause | Fix status |
| --- | --- | --- | --- |
| DOM-1 | Invalid panel/specimen-type pairs (for example Electrolytes on Whole Blood or Urine; FBC on Serum) | The generator draws the specimen type uniformly from the whole vocabulary, independent of panel | **Open.** Constrained by `lab-domain-constraints.md`; fix adds a generator constraint, a contract test and an `invalid_specimen_for_panel` DQA rule, and regenerates the manifest, hashes and percentile baseline |
| DAX-1 | Four of six percentile measures read lower than the SQL baseline | Confirmed: `PERCENTILEX.INC` includes blank rows while `PERCENTILE_CONT` excludes NULLs | **Fixed.** All six measures re-authored with the `FILTER(..., NOT ISBLANK(...))` wrapper; all 24 per-site values now agree with the SQL baseline — see [stage-09-measure-fix.md](stage-09-measure-fix.md) |

## What this baseline proves, and what it does not

It proves the end-to-end path: Import over the SSH forward, the star semantic model with conformed keys, the exception fact reconciling to the manifest with matching warehouse denominators, and a drillthrough that reaches detail rows. It does not prove measure correctness — two of six percentile measures are correct at this baseline, and the report is knowingly committed in that state with both defects recorded rather than presented as finished.
