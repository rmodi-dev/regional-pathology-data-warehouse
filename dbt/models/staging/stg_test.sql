WITH ranked AS (
    SELECT
        CAST(test_code AS NVARCHAR(20)) AS test_code,
        CAST(test_name AS NVARCHAR(120)) AS test_name,
        CAST(unit AS NVARCHAR(20)) AS unit,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(test_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'test') }}
)
SELECT test_code, test_name, unit, batch_id
FROM ranked
WHERE rn = 1
