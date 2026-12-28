WITH ranked AS (
    SELECT
        CAST(message_id AS NVARCHAR(20)) AS message_id,
        CAST(channel_code AS NVARCHAR(20)) AS channel_code,
        CAST(message_type AS NVARCHAR(20)) AS message_type,
        CAST(specimen_id AS NVARCHAR(40)) AS specimen_id,
        CAST(test_code AS NVARCHAR(20)) AS test_code,
        TRY_CAST(sent_at_utc AS DATETIME2) AS sent_at_utc,
        CAST(ack_code AS NVARCHAR(10)) AS ack_code,
        TRY_CAST(ack_at_utc AS DATETIME2) AS ack_at_utc,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(message_id AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'interface_message') }}
)
SELECT
    message_id,
    channel_code,
    message_type,
    specimen_id,
    test_code,
    sent_at_utc,
    ack_code,
    ack_at_utc,
    batch_id
FROM ranked
WHERE rn = 1
