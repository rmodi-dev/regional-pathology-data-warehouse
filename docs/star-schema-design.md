# Star Schema Design

The warehouse is a Kimball-style star in the `core` schema of the `rpdw` database. All data is synthetic. Every relation here is built and owned by dbt (D7); the SQLAlchemy models in `src/rpdw/models.py` map them for typed reads and never create or alter them (D36).

## Where the star sits in the pipeline

```mermaid
flowchart LR
    gen["Synthetic generator<br/>seeded, multi-site"] --> raw["raw.landing_batch<br/>batch manifest + hash"]
    raw --> stg["staging views<br/>typed, deduplicated"]
    stg --> dqa{"DQA rules<br/>DAMA-tagged"}
    dqa -->|pass| core["core star schema"]
    dqa -->|fail| quarantine["quarantine<br/>never dropped"]
    core --> bi["Power BI semantic model<br/>Import mode"]
    quarantine --> exceptions["DQA exception fact"]
    exceptions --> bi
```

## Fact grain

`core.fact_result` carries **one row per specimen-test result line**: the pair `(specimen_id, test_code)` is unique and is the declared grain. A specimen ordered as a panel produces one row per analyte, which is the finest unit at which turnaround is measurable. Coarser grains — per specimen, per panel, per site-day — are aggregations of this table, not separate facts.

Turnaround timestamps are stored as UTC `DATETIME2`, never as pre-computed durations. `received_at_utc` is specimen-level and denormalised onto every result line; `resulted_at_utc`, `authorised_at_utc` and `reported_at_utc` are result-level and nullable because a line may not have completed. The three interval measures are derived in stage 8, where negative intervals are routed to DQA rather than clamped. `batch_id` links every row to `raw.landing_batch`, so any figure on a dashboard traces back to the load that produced it.

## Entity relationship diagram

```mermaid
erDiagram
    DIM_REGION ||--o{ DIM_SITE : "classifies"
    DIM_SITE ||--o{ FACT_RESULT : "received at"
    DIM_TEST_PANEL ||--o{ FACT_RESULT : "ordered as"
    DIM_TEST ||--o{ FACT_RESULT : "measured by"
    DIM_SPECIMEN_TYPE ||--o{ FACT_RESULT : "collected as"
    DIM_DATE ||--o{ FACT_RESULT : "received on"
    DIM_TEST_PANEL ||--o{ BRIDGE_PANEL_TEST : "contains"
    DIM_TEST ||--o{ BRIDGE_PANEL_TEST : "member of"

    DIM_REGION {
        char region_sk PK
        nvarchar region_code UK
        nvarchar region_name
    }
    DIM_SITE {
        char site_sk PK
        nvarchar site_code
        nvarchar site_name
        char region_sk FK
        datetime2 valid_from
        datetime2 valid_to
        bit is_current
    }
    DIM_SPECIMEN_TYPE {
        char specimen_type_sk PK
        nvarchar specimen_type_code UK
        nvarchar specimen_type_name
    }
    DIM_TEST {
        char test_sk PK
        nvarchar test_code UK
        nvarchar test_name
        nvarchar unit
    }
    DIM_TEST_PANEL {
        char panel_sk PK
        nvarchar panel_code
        nvarchar panel_name
        datetime2 valid_from
        datetime2 valid_to
        bit is_current
    }
    BRIDGE_PANEL_TEST {
        char panel_sk PK
        char test_sk PK
    }
    DIM_DATE {
        int date_sk PK
        date calendar_date UK
        smallint calendar_year
        smallint calendar_month
        smallint calendar_day
        smallint iso_weekday
        nvarchar month_name
    }
    FACT_RESULT {
        char result_sk PK
        nvarchar specimen_id UK
        nvarchar test_code UK
        char site_sk FK
        char panel_sk FK
        char test_sk FK
        char specimen_type_sk FK
        int received_date_sk FK
        bigint batch_id
        datetime2 received_at_utc
        datetime2 resulted_at_utc
        datetime2 authorised_at_utc
        datetime2 reported_at_utc
    }
```

## Dimensions and slowly-changing strategy

| Relation | Type | Strategy | Reason |
| --- | --- | --- | --- |
| `core.dim_region` | Conformed dimension | SCD1 | Region is the single geographic label; corrections overwrite, they do not create history |
| `core.dim_site` | Conformed dimension | SCD2 | Site name and region assignment change; historical results keep the attributes true when the specimen was received |
| `core.dim_specimen_type` | Lookup dimension | SCD1 | Small controlled vocabulary; a rename is a correction, not a new business entity |
| `core.dim_test` | Conformed dimension | SCD1 | Analyte identity is stable; unit corrections are corrections |
| `core.dim_test_panel` | Conformed dimension | SCD2 | Panel composition and naming change; historical ordering context must survive |
| `core.dim_date` | Generated spine | Static | A contiguous calendar spine makes time-series aggregation independent of fact coverage |

A new SCD2 version closes the prior row by setting its `valid_to` to the new `valid_from`, so intervals are contiguous and non-overlapping for a given natural key. Facts join to the version whose interval contains `received_at_utc`, which is what makes a historical report reproduce exactly.

```mermaid
flowchart LR
    v1["site_sk = H<br/>SITE-A · name v1<br/>valid_from t0 · valid_to t1<br/>is_current = 0"]
    v2["site_sk = H2<br/>SITE-A · name v2<br/>valid_from t1 · valid_to NULL<br/>is_current = 1"]
    v1 -->|"attribute change at t1 closes v1"| v2
```

## Bridge rationale

`core.bridge_panel_test` resolves the many-to-many between panels and analytes: one row per `(panel_sk, test_sk)` membership, with a composite primary key on that pair. Joining it into the fact's aggregation path would fan out rows and double-count turnaround. It is queried for membership questions — tests per panel, panels per test — and stays out of the fact path.

```mermaid
flowchart TB
    subgraph factpath["Fact aggregation path"]
        f["fact_result"] --- d1["conformed dimensions"]
    end
    subgraph membership["Membership questions only"]
        p["dim_test_panel"] --- b["bridge_panel_test"] --- t["dim_test"]
    end
    factpath -. "never joined together" .- membership
```

## Semantic model consumed by Power BI

The BI surface imports the star, not the bridge. Measures are defined over the fact and filtered by conformed dimensions; the DQA exception fact shares the same dimensions so a reviewer can drill from an exception rate to the records behind it.

```mermaid
flowchart TB
    subgraph semantic["Power BI semantic model - Import mode"]
        fact["fact_result"]
        site["dim_site"]
        panel["dim_test_panel"]
        test["dim_test"]
        spec["dim_specimen_type"]
        cal["dim_date"]
        region["dim_region"]
        exc["fact_dqa_exception"]
    end
    site --> fact
    panel --> fact
    test --> fact
    spec --> fact
    cal --> fact
    region --> site
    site --> exc
    cal --> exc
    fact --> m1["Turnaround measures<br/>receipt-to-result<br/>receipt-to-authorise<br/>result-to-report"]
    exc --> m2["Exception measures<br/>rate by site and rule"]
```

## Surrogate keys

Every surrogate key is a deterministic lowercase SHA-256 hex string in `CHAR(64)`, computed in T-SQL over a delimited natural key: the natural code alone for SCD1 dimensions, the natural code plus the ISO `valid_from` for SCD2 versions, and `specimen_id|test_code` for the fact. Determinism means a full rebuild reproduces identical keys, which is what makes the stage-6 double-run zero-delta check meaningful. `dim_date` is the deliberate exception: its key is the integer `yyyymmdd`, readable in queries and naturally sortable.

## Referential integrity

Foreign keys are declared in the ORM as join paths and asserted by dbt `relationships` tests; they are not created as physical constraints. dbt's SQL Server table materialisation is CTAS-based, and warehouse loads conventionally avoid constraint checking on the write path. The guarantee is therefore a tested one, and the test is part of the gate rather than an assumption (D38).

## Ownership boundary

```mermaid
flowchart LR
    subgraph alembic["Alembic owns"]
        schemas["schemas: raw, staging, core, audit"]
        landing["raw.landing_batch"]
        audit["audit.event"]
    end
    subgraph dbt["dbt owns"]
        staging["staging views"]
        star["core dimensions, bridge, facts"]
    end
    orm["SQLAlchemy models<br/>read mappings only"] -.->|"maps, never emits DDL"| star
```

Alembic's `target_metadata` stays `None`, so autogenerate can never propose a change to a dbt-owned object. Two owners for one object is the failure this boundary exists to prevent.
