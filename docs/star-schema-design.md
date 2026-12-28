# Star Schema Design

The warehouse is a Kimball-style constellation in the `core` schema of the `rpdw` database: one conformed dimension set shared by several facts at different grains. All data is synthetic. Every relation here is built and owned by dbt (D7); the SQLAlchemy models in `src/rpdw/models.py` map them for typed reads and never create or alter them (D36).

## Where the star sits in the pipeline

```mermaid
flowchart LR
    gen["Synthetic generator<br/>seeded, multi-site"] --> raw["raw payload + landing_batch<br/>batch manifest + hash"]
    raw --> stg["staging views<br/>typed, deduplicated"]
    stg --> dqa{"DQA rules<br/>DAMA-tagged"}
    dqa -->|pass| core["core constellation"]
    dqa -->|fail| quarantine["audit.quarantine<br/>never dropped"]
    core --> bi["Power BI semantic model<br/>Import mode"]
    quarantine --> exceptions["fact_dqa_exception"]
    exceptions --> bi
```

## Facts and their grains

| Fact | Grain | Notes |
| --- | --- | --- |
| `fact_result` | one row per `(specimen_id, test_code)` | The finest unit at which turnaround is measurable. Coarser grains are aggregations, not separate facts |
| `fact_dqa_exception` | one row per `(rule_name, source_relation, source_row_id)` | Append-only: first detection survives a quarantine refresh |
| `fact_refresh` | one row per landed batch | The refresh trail; every core row traces to a load |
| `fact_audit_event` | one row per audit event | Append-only; grows as the pipeline runs |
| `fact_referral` | one row per referral | Spoke-to-hub transport of a specimen |
| `fact_interface_message` | one row per interface message | HL7/ASTM traffic with a normalised outcome |

Turnaround timestamps are UTC `DATETIME2`. `received_at_utc` is specimen-level and denormalised onto every result line; `resulted_at_utc`, `authorised_at_utc` and `reported_at_utc` are result-level and nullable because a line may not have completed. The three intervals are persisted in minutes, each beside its declared target ceiling and a breach flag; a negative interval is routed to DQA, never clamped. `batch_id` links every fact row to `raw.landing_batch`.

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
    DIM_SITE ||--o{ FACT_DQA_EXCEPTION : "detected at"
    DIM_DATE ||--o{ FACT_DQA_EXCEPTION : "detected on"
    DIM_DATE ||--o{ FACT_REFRESH : "loaded on"
    DIM_DATE ||--o{ FACT_AUDIT_EVENT : "occurred on"
    DIM_SITE ||--o{ FACT_REFERRAL : "referring"
    DIM_SITE ||--o{ FACT_REFERRAL : "performing"
    DIM_DATE ||--o{ FACT_REFERRAL : "received on"
    DIM_SITE ||--o{ FACT_INTERFACE_MESSAGE : "sent from"
    DIM_DATE ||--o{ FACT_INTERFACE_MESSAGE : "sent on"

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
    DIM_SITE_ROLE {
        nvarchar site_code PK
        nvarchar site_role
    }
    DIM_SLA_TARGET {
        nvarchar panel_code PK
        nvarchar interval_name PK
        int target_minutes
    }
    DIM_DATA_DICTIONARY {
        nvarchar relation_name PK
        nvarchar column_name PK
        nvarchar relation_purpose
        int ordinal_position
        nvarchar data_type
        bit is_nullable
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
        int receipt_to_result_minutes
        int receipt_to_authorise_minutes
        int result_to_report_minutes
        int receipt_to_result_target_minutes
        int receipt_to_authorise_target_minutes
        int result_to_report_target_minutes
        int receipt_to_result_breach
        int receipt_to_authorise_breach
        int result_to_report_breach
    }
    FACT_DQA_EXCEPTION {
        nvarchar rule_name PK
        nvarchar source_relation PK
        bigint source_row_id PK
        nvarchar dama_dimension
        nvarchar severity
        bigint batch_id
        nvarchar specimen_id
        nvarchar test_code
        char site_sk FK
        int date_sk FK
        nvarchar payload
        datetime2 detected_at_utc
    }
    FACT_REFRESH {
        bigint batch_id PK
        nvarchar source_name
        char content_sha256
        int row_count
        datetime2 loaded_at_utc
        int load_date_sk FK
    }
    FACT_AUDIT_EVENT {
        bigint event_id PK
        datetime2 occurred_at_utc
        nvarchar account
        nvarchar action
        nvarchar client_address
        nvarchar detail
        int event_date_sk FK
    }
    FACT_REFERRAL {
        nvarchar referral_id PK
        nvarchar specimen_id
        char referring_site_sk FK
        char performing_site_sk FK
        datetime2 dispatched_at_utc
        datetime2 received_at_utc
        int transport_minutes
        int received_date_sk FK
        bigint batch_id
    }
    FACT_INTERFACE_MESSAGE {
        nvarchar message_id PK
        nvarchar channel_code
        nvarchar instrument_code
        nvarchar site_code
        char site_sk FK
        nvarchar protocol
        nvarchar direction
        nvarchar message_type
        nvarchar ack_code
        nvarchar ack_outcome
        datetime2 sent_at_utc
        datetime2 ack_at_utc
        int ack_seconds
        int sent_date_sk FK
        bigint batch_id
    }
```

## Dimensions and slowly-changing strategy

| Relation | Type | Strategy | Reason |
| --- | --- | --- | --- |
| `core.dim_region` | Conformed dimension | SCD1 | Region is the single geographic label; corrections overwrite |
| `core.dim_site` | Conformed dimension | SCD2 | Site name and region assignment change; historical rows keep the attributes true at their event timestamp |
| `core.dim_specimen_type` | Lookup dimension | SCD1 | Small controlled vocabulary; a rename is a correction |
| `core.dim_test` | Conformed dimension | SCD1 | Analyte identity is stable |
| `core.dim_test_panel` | Conformed dimension | SCD2 | Panel composition and naming change; historical ordering context survives |
| `core.dim_date` | Generated spine | Static | A contiguous calendar spine makes time-series aggregation independent of fact coverage |
| `core.dim_site_role` | Declared policy | Static | Generated from the routing declaration, keyed on the site entity rather than a version |
| `core.dim_sla_target` | Declared policy | Static | Generated from the target declaration, keyed on panel code and interval |
| `core.dim_data_dictionary` | Derived metadata | Static | Generated from the read mappings; describes the constellation itself |

A new SCD2 version closes the prior row by setting its `valid_to` to the new `valid_from`, so intervals are contiguous and non-overlapping for a natural key. Each fact joins to the version whose interval contains **its own event timestamp**: receipt for `fact_result`, detection for `fact_dqa_exception`, dispatch and receipt respectively for the two referral keys, send time for `fact_interface_message`. Those joins are LEFT, so an event predating the first version keeps its row with a NULL key rather than being silently dropped — observed once in the referral fact and once in the message log at the reference seed.

```mermaid
flowchart LR
    v1["site_sk = H<br/>SITE-A · name v1<br/>valid_from t0 · valid_to t1<br/>is_current = 0"]
    v2["site_sk = H2<br/>SITE-A · name v2<br/>valid_from t1 · valid_to NULL<br/>is_current = 1"]
    v1 -->|"attribute change at t1 closes v1"| v2
```

## Bridge rationale

`core.bridge_panel_test` resolves the many-to-many between panels and analytes: one row per `(panel_sk, test_sk)` membership, composite primary key on that pair. Joining it into a fact's aggregation path would fan out rows and double-count turnaround. It answers membership questions and stays out of every fact path.

```mermaid
flowchart TB
    subgraph factpath["Fact aggregation path"]
        f["any core fact"] --- d1["conformed dimensions"]
    end
    subgraph membership["Membership questions only"]
        p["dim_test_panel"] --- b["bridge_panel_test"] --- t["dim_test"]
    end
    factpath -. "never joined together" .- membership
```

## Semantic model consumed by Power BI

The constellation has sixteen relations; the semantic model imports a **declared subset**, recorded in `powerbi/measures.json` as `imported_tables` and pinned to the committed TMDL by a contract test. The star grows ahead of the report, so the import list is the contract rather than the whole star. The bridge is never imported.

Currently imported: `fact_result`, `fact_dqa_exception`, `dim_site`, `dim_region`, `dim_test_panel`, `dim_test`, `dim_specimen_type`, `dim_date`. The seven-visible / two-hidden page architecture widens this list as its pages land; the remaining relations are built and tested but not yet imported.

```mermaid
flowchart TB
    subgraph semantic["Power BI semantic model - Import mode, current subset"]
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
    fact --> m1["Turnaround measures<br/>three intervals, median and p90"]
    exc --> m2["Exception measures<br/>count and rate by site and rule"]
```

## Surrogate keys

Dimension and result-fact surrogate keys are deterministic lowercase SHA-256 hex in `CHAR(64)`, computed in T-SQL over a delimited natural key: the natural code alone for SCD1, the code plus the ISO `valid_from` for SCD2 versions, and `specimen_id|test_code` for `fact_result`. Determinism means a full rebuild reproduces identical keys, which is what makes the double-run zero-delta check meaningful.

Deliberate exceptions, all natural keys: `dim_date` uses the integer `yyyymmdd`; the append-only and event facts key on their own business identifiers (`fact_dqa_exception` on rule/relation/source-row, `fact_refresh` on batch, `fact_audit_event` on event id, `fact_referral` on referral id, `fact_interface_message` on message id); and the three generated or declared dimensions key on their natural codes. A hashed surrogate would add nothing to a relation that is already unique on a stable natural key.

## Referential integrity

Foreign keys are declared in the ORM as join paths and asserted by dbt `relationships` tests; they are not physical constraints, because dbt's SQL Server table materialisation is CTAS-based. The guarantee is a tested one and the test is part of the gate (D38). Nullable keys are deliberate and documented above, not omissions.

## Ownership boundary

```mermaid
flowchart LR
    subgraph alembic["Alembic owns"]
        schemas["schemas: raw, staging, core, audit"]
        landing["raw.landing_batch + raw payload"]
        audit["audit.event, audit.quarantine"]
    end
    subgraph dbt["dbt owns"]
        staging["staging views"]
        star["core dimensions, bridge, facts"]
    end
    orm["SQLAlchemy models<br/>read mappings only"] -.->|"maps, never emits DDL"| star
```

Alembic's `target_metadata` stays `None`, so autogenerate can never propose a change to a dbt-owned object. Two owners for one object is the failure this boundary exists to prevent.
