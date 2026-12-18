WITH ranked AS (
    SELECT
        CAST(site_code AS NVARCHAR(20)) AS site_code,
        CAST(site_name AS NVARCHAR(120)) AS site_name,
        CAST(region_code AS NVARCHAR(20)) AS region_code,
        TRY_CAST(valid_from_utc AS DATETIME2) AS valid_from_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY
                CAST(site_code AS NVARCHAR(20)),
                TRY_CAST(valid_from_utc AS DATETIME2)
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'site') }}
)
SELECT site_code, site_name, region_code, valid_from_utc, batch_id
FROM ranked
WHERE rn = 1
