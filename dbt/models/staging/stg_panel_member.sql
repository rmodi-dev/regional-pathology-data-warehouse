WITH ranked AS (
    SELECT
        CAST(panel_code AS NVARCHAR(20)) AS panel_code,
        TRY_CAST(panel_valid_from_utc AS DATETIME2) AS panel_valid_from_utc,
        CAST(test_code AS NVARCHAR(20)) AS test_code,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY
                CAST(panel_code AS NVARCHAR(20)),
                TRY_CAST(panel_valid_from_utc AS DATETIME2),
                CAST(test_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'panel_member') }}
)
SELECT panel_code, panel_valid_from_utc, test_code, batch_id
FROM ranked
WHERE rn = 1
