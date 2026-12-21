# Power BI report specification

All data is synthetic; no PHI anywhere. The report imports the star schema from the warehouse over the SSH forward (ADR 0005) in Import mode. The DAX measure definitions live in [measures.json](measures.json); the accessibility rules live in [accessibility.md](accessibility.md). The `.pbip` project is authored in Power BI Desktop and committed; the compiled `.pbix` ships only as a Release artifact (ADR 0004).

## Semantic model

Import these eight tables; the bridge and the raw/staging/audit relations are not imported.

| Table | Role |
| --- | --- |
| fact_result | Fact: one row per specimen-test result line, with the three interval columns |
| fact_dqa_exception | Fact: one row per quarantined source row, with site_sk and date_sk |
| dim_site | Conformed site dimension (SCD2) |
| dim_region | Conformed region dimension |
| dim_specimen_type | Conformed specimen-type dimension |
| dim_test | Conformed test dimension |
| dim_test_panel | Conformed panel dimension (SCD2) |
| dim_date | Calendar spine; mark as the date table |

Relationships (single-direction, dimension to fact; the warehouse has no physical foreign keys, so create them in the model):

| From (one) | To (many) |
| --- | --- |
| dim_site[site_sk] | fact_result[site_sk] |
| dim_site[site_sk] | fact_dqa_exception[site_sk] |
| dim_region[region_sk] | dim_site[region_sk] |
| dim_specimen_type[specimen_type_sk] | fact_result[specimen_type_sk] |
| dim_test[test_sk] | fact_result[test_sk] |
| dim_test_panel[panel_sk] | fact_result[panel_sk] |
| dim_date[date_sk] | fact_result[received_date_sk] |
| dim_date[date_sk] | fact_dqa_exception[date_sk] |

`dim_date` plays two roles: receipt date for `fact_result`, detection date for `fact_dqa_exception`. Both relationships stay active; a date slicer filters each fact by its own date key. `fact_dqa_exception[site_sk]` is NULL for `unknown_site` exceptions, so those rows fall under a blank site grouping — surface them by rule rather than hiding them.

## Measures

Create the nine measures from [measures.json](measures.json) in their named tables. The six turnaround measures use `PERCENTILEX.INC` over the interval columns and are read in a site filter context; the three exception measures are counts and a rate. The exception rate is a review ratio of exception rows to result lines, not a strict proportion (the exception grain includes specimen-level rows).

## Pages

Drillthrough only fires when the **source visual contains the drillthrough field**, so the source page must carry that field. The wiring below reflects the report as built.

### Overview

A matrix with `dim_site[site_code]` on rows and the six turnaround measures on values, a `dim_date` slicer on `calendar_date` (receipt date, Between style), and a card for the overall Receipt to Result Median. A visible text box declares the data is synthetic.

### Site Comparison

A clustered bar chart of Receipt to Result P90 by `dim_site[site_code]` with data labels on, a matrix of all six measures by site, and a `dim_region[region_name]` dropdown slicer. A **panel table** carries `dim_test_panel[panel_name]` and Receipt to Result Median; this is the drillthrough source, because it is the visual on this page that contains `panel_name`. Conditional formatting is label-backed, never color-only.

### Specimen-Panel

The drillthrough target on `dim_test_panel[panel_name]`, with the auto-added back button. A card shows the drilled panel, a matrix shows Receipt to Result Median by `dim_specimen_type[specimen_type_name]`, and a detail table lists `fact_result` rows (specimen_id, test_code, the three interval columns). Right-click a panel in the Site Comparison panel table to arrive here filtered to that panel.

### DQA Exceptions

A matrix of Exception Count by `fact_dqa_exception[rule_name]` and `[dama_dimension]`, a bar of Exception Count by `dim_site[site_code]` with data labels on, the Exception Rate measure as a card, and a quarantined-records table (specimen_id, rule_name, severity, source_relation, payload). Clicking a rule row or a site bar **cross-filters** the records table, which is how a reviewer reaches the records behind an exception rate; visual interactions are set to Filter, not Highlight. Exceptions whose site cannot resolve appear under a blank site bucket and are surfaced by the rule matrix.
