-- Result-grain DQA surface: raw, pre-cast and pre-dedup, so over-length codes and
-- duplicate business keys are still visible. Staging truncates and deduplicates;
-- evaluating it would hide exactly the defects DQA exists to find.
WITH specimen AS (
    SELECT
        raw_row_id, specimen_id, site_code, specimen_type_code, received_at_utc,
        ROW_NUMBER() OVER (
            PARTITION BY specimen_id ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'specimen') }}
)
SELECT
    r.raw_row_id                                        AS source_row_id,
    r.batch_id,
    r.specimen_id,
    r.test_code,
    s.site_code,
    s.specimen_type_code,
    TRY_CAST(s.received_at_utc AS DATETIME2)            AS received_at_utc,
    TRY_CAST(r.resulted_at_utc AS DATETIME2)            AS resulted_at_utc,
    TRY_CAST(r.authorised_at_utc AS DATETIME2)          AS authorised_at_utc,
    TRY_CAST(r.reported_at_utc AS DATETIME2)            AS reported_at_utc,
    CASE
        WHEN r.resulted_at_utc <> ''
             AND TRY_CAST(r.resulted_at_utc AS DATETIME2) IS NULL
        THEN 1 ELSE 0
    END                                                 AS resulted_at_unparseable,
    ROW_NUMBER() OVER (
        PARTITION BY r.specimen_id, r.test_code ORDER BY r.batch_id, r.raw_row_id
    )                                                   AS key_ordinal
FROM {{ source('raw', 'result') }} AS r
INNER JOIN specimen AS s
    ON s.specimen_id = r.specimen_id AND s.rn = 1
