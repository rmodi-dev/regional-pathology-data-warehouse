WITH ranked AS (
    SELECT
        CAST(referral_id AS NVARCHAR(20)) AS referral_id,
        CAST(specimen_id AS NVARCHAR(40)) AS specimen_id,
        CAST(referring_site_code AS NVARCHAR(20)) AS referring_site_code,
        CAST(performing_site_code AS NVARCHAR(20)) AS performing_site_code,
        TRY_CAST(dispatched_at_utc AS DATETIME2) AS dispatched_at_utc,
        TRY_CAST(received_at_utc AS DATETIME2) AS received_at_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(referral_id AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'referral') }}
)
SELECT
    referral_id,
    specimen_id,
    referring_site_code,
    performing_site_code,
    dispatched_at_utc,
    received_at_utc,
    batch_id
FROM ranked
WHERE rn = 1
