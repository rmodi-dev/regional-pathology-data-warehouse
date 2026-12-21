# Stage 9 measure fix — DAX percentiles reconciled to the SQL baseline

All data is synthetic. This records the fix for DAX-1, which was opened at the four-page baseline. Observed output only.

## What changed

All six turnaround measures were re-authored in Power BI Desktop with an explicit blank-excluding iterator, matching the registry committed under D83. The pattern, shown for one measure:

```dax
PERCENTILEX.INC(
    FILTER(fact_result, NOT ISBLANK(fact_result[receipt_to_authorise_minutes])),
    fact_result[receipt_to_authorise_minutes],
    0.5
)
```

Receipt-to-result carries the same wrapper for uniformity. It has no blank rows, so the filter is a no-op there (D83).

## Observed comparison after the fix

Read from the Overview page's "Turnaround by Site (Minutes)" matrix with the receipt-date slicer spanning the full window (01/01/2024 to 21/12/2026). DAX values are displayed to two decimals.

| Site | Measure | DAX (displayed) | SQL baseline | Agreement |
| --- | --- | --- | --- | --- |
| SITE-N1 | Receipt to Result Median | 132.00 | 132.0 | match |
| SITE-N1 | Receipt to Result P90 | 220.00 | 220.0 | match |
| SITE-N1 | Receipt to Authorise Median | 194.00 | 194.0 | match |
| SITE-N1 | Receipt to Authorise P90 | 284.50 | 284.5 | match |
| SITE-N1 | Result to Report Median | 153.00 | 153.0 | match |
| SITE-N1 | Result to Report P90 | 237.00 | 237.0 | match |
| SITE-N2 | Receipt to Result Median | 141.00 | 141.0 | match |
| SITE-N2 | Receipt to Result P90 | 221.00 | 221.0 | match |
| SITE-N2 | Receipt to Authorise Median | 201.00 | 201.0 | match |
| SITE-N2 | Receipt to Authorise P90 | 292.70 | 292.70000000000005 | within 1e-6 |
| SITE-N2 | Result to Report Median | 153.00 | 153.0 | match |
| SITE-N2 | Result to Report P90 | 237.00 | 237.0 | match |
| SITE-S1 | Receipt to Result Median | 140.00 | 140.0 | match |
| SITE-S1 | Receipt to Result P90 | 222.00 | 222.0 | match |
| SITE-S1 | Receipt to Authorise Median | 201.00 | 201.0 | match |
| SITE-S1 | Receipt to Authorise P90 | 293.00 | 293.0 | match |
| SITE-S1 | Result to Report Median | 152.00 | 152.0 | match |
| SITE-S1 | Result to Report P90 | 236.00 | 236.0 | match |
| SITE-S2 | Receipt to Result Median | 139.00 | 139.0 | match |
| SITE-S2 | Receipt to Result P90 | 221.00 | 221.0 | match |
| SITE-S2 | Receipt to Authorise Median | 197.00 | 197.0 | match |
| SITE-S2 | Receipt to Authorise P90 | 293.00 | 293.0 | match |
| SITE-S2 | Result to Report Median | 155.00 | 155.0 | match |
| SITE-S2 | Result to Report P90 | 241.00 | 241.0 | match |

All 24 values agree. The one interpolated value, SITE-N2 Receipt to Authorise P90, displays 292.70 against the baseline's 292.70000000000005; the difference is the IEEE-754 tail, far inside the 1e-6 tolerance. The Site Comparison page's "All Turnaround Measures by Site" matrix shows the same corrected figures.

## Denominators and blank shares

Read per site alongside the diagnostic, and reconciled to the warehouse totals.

| Site | Result Count | Blank authorise rows | Blank share |
| --- | --- | --- | --- |
| SITE-N1 | 1521 | 215 | 14.14% |
| SITE-N2 | 1601 | 247 | 15.43% |
| SITE-S1 | 1663 | 237 | 14.25% |
| SITE-S2 | 1790 | 277 | 15.47% |
| Total | 6575 | 976 | 14.84% |

The total matches `core.fact_result` at 6575 and is consistent with the generator's 0.15 incomplete fraction. `core.fact_dqa_exception` remains 50, and the DQA page still displays 0.76%.

## Method and cleanup

The comparison used the existing Overview matrix rather than a new visual, because it already carries `site_code` on rows and all six measures on values. The temporary diagnostic page and the two `Diag` measures were deleted, the project saved, and the page folder removed from disk before staging. The report carries four pages and the nine registry measures only.

## Defect status

DAX-1 is **fixed**: the registry and the artifact agree, and every per-site percentile reconciles to the SQL baseline.

DOM-1 remains **open** and is visible on the Specimen-Panel page, whose median-by-specimen-type matrix lists specimen types that are invalid for the drilled panel. In the export taken during this gate, Full Blood Count was drilled and showed Plasma, Serum and Urine alongside Whole Blood; a full blood count requires EDTA whole blood, so those pairs are clinically impossible. The fix is the panel-to-specimen constraint in `lab-domain-constraints.md`, delivered with the data-model v2 series, and it regenerates the defect manifest, the determinism hashes and the percentile baseline.

## Artifact scope

This commit carries the six measure edits, the removal of the temporary diagnostic page, and the one-time end-of-file normalisation across the generated tree that D82 predicted. The text fixers no longer touch that tree, so subsequent Desktop saves produce meaningful diffs rather than whitespace churn.

## Evidence artifacts

A four-page PDF export was produced during this gate but exceeded the repository's 500 KB added-file guard. The guard was not raised; the evidence is captured as screenshots instead, which is this project's established format.

The post-fix capture is `stage-09-reconciled-overview.png`, `stage-09-reconciled-site-comparison.png`, `stage-09-reconciled-specimen-panel.png` and `stage-09-reconciled-dqa-exceptions.png`. The four `stage-09-<page>.png` files committed at the baseline are the pre-fix capture and belong to `stage-09-baseline-report.md`; they are deliberately left untouched so that record's artifacts still match its text. Clarifying those filenames is a documentation-review item for stage 15.
