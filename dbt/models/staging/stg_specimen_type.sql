WITH ranked AS (
    SELECT
        CAST(specimen_type_code AS NVARCHAR(20)) AS specimen_type_code,
        CAST(specimen_type_name AS NVARCHAR(80)) AS specimen_type_name,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(specimen_type_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'specimen_type') }}
)
SELECT specimen_type_code, specimen_type_name, batch_id
FROM ranked
WHERE rn = 1
