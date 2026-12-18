WITH ranked AS (
    SELECT
        CAST(region_code AS NVARCHAR(20)) AS region_code,
        CAST(region_name AS NVARCHAR(80)) AS region_name,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(region_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'region') }}
)
SELECT region_code, region_name, batch_id
FROM ranked
WHERE rn = 1
