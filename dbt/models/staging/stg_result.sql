WITH clean AS (
    SELECT r.*
    FROM {{ source('raw', 'result') }} AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM {{ source('audit', 'quarantine') }} AS q
        WHERE q.source_relation = 'result' AND q.source_row_id = r.raw_row_id
    )
),
ranked AS (
    SELECT
        CAST(specimen_id AS NVARCHAR(40)) AS specimen_id,
        CAST(test_code AS NVARCHAR(20)) AS test_code,
        TRY_CAST(resulted_at_utc AS DATETIME2) AS resulted_at_utc,
        TRY_CAST(authorised_at_utc AS DATETIME2) AS authorised_at_utc,
        TRY_CAST(reported_at_utc AS DATETIME2) AS reported_at_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY
                CAST(specimen_id AS NVARCHAR(40)),
                CAST(test_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM clean
)
SELECT specimen_id, test_code, resulted_at_utc, authorised_at_utc, reported_at_utc, batch_id
FROM ranked
WHERE rn = 1
