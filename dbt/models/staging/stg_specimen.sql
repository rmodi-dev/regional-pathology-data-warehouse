WITH clean AS (
    SELECT s.*
    FROM {{ source('raw', 'specimen') }} AS s
    WHERE NOT EXISTS (
        SELECT 1
        FROM {{ source('audit', 'quarantine') }} AS q
        WHERE q.source_relation = 'specimen' AND q.source_row_id = s.raw_row_id
    )
),
ranked AS (
    SELECT
        CAST(specimen_id AS NVARCHAR(40)) AS specimen_id,
        CAST(site_code AS NVARCHAR(20)) AS site_code,
        CAST(panel_code AS NVARCHAR(20)) AS panel_code,
        CAST(specimen_type_code AS NVARCHAR(20)) AS specimen_type_code,
        TRY_CAST(received_at_utc AS DATETIME2) AS received_at_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(specimen_id AS NVARCHAR(40))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM clean
)
SELECT specimen_id, site_code, panel_code, specimen_type_code, received_at_utc, batch_id
FROM ranked
WHERE rn = 1
