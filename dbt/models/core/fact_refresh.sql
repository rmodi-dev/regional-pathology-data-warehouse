SELECT
    b.batch_id,
    b.source_name,
    b.content_sha256,
    b.row_count,
    b.loaded_at_utc,
    CAST(
        YEAR(b.loaded_at_utc) * 10000 + MONTH(b.loaded_at_utc) * 100 + DAY(b.loaded_at_utc)
        AS INT
    ) AS load_date_sk
FROM {{ source('raw', 'landing_batch') }} AS b
