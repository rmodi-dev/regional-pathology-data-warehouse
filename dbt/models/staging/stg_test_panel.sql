WITH ranked AS (
    SELECT
        CAST(panel_code AS NVARCHAR(20)) AS panel_code,
        CAST(panel_name AS NVARCHAR(120)) AS panel_name,
        TRY_CAST(valid_from_utc AS DATETIME2) AS valid_from_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY
                CAST(panel_code AS NVARCHAR(20)),
                TRY_CAST(valid_from_utc AS DATETIME2)
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'test_panel') }}
)
SELECT panel_code, panel_name, valid_from_utc, batch_id
FROM ranked
WHERE rn = 1
