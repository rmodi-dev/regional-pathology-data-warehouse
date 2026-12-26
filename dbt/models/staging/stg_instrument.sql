WITH ranked AS (
    SELECT
        CAST(instrument_code AS NVARCHAR(20)) AS instrument_code,
        CAST(site_code AS NVARCHAR(20)) AS site_code,
        CAST(instrument_name AS NVARCHAR(120)) AS instrument_name,
        CAST(analyser_model AS NVARCHAR(60)) AS analyser_model,
        CAST(protocol AS NVARCHAR(10)) AS protocol,
        batch_id,
        ROW_NUMBER() OVER (
            PARTITION BY CAST(instrument_code AS NVARCHAR(20))
            ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'instrument') }}
)
SELECT instrument_code, site_code, instrument_name, analyser_model, protocol, batch_id
FROM ranked
WHERE rn = 1
