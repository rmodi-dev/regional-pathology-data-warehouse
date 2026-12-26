WITH ranked AS (
    SELECT
        CAST(channel_code AS NVARCHAR(20)) AS channel_code,
        CAST(instrument_code AS NVARCHAR(20)) AS instrument_code,
        CAST(protocol AS NVARCHAR(10)) AS protocol,
        CAST(direction AS NVARCHAR(20)) AS direction,
        CAST(endpoint AS NVARCHAR(120)) AS endpoint,
        TRY_CAST(established_at_utc AS DATETIME2) AS established_at_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(channel_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'interface_channel') }}
)
SELECT
    channel_code,
    instrument_code,
    protocol,
    direction,
    endpoint,
    established_at_utc,
    batch_id
FROM ranked
WHERE rn = 1
