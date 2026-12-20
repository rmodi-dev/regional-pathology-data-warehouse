{{ config(
    materialized='incremental',
    incremental_strategy='append'
) }}

SELECT
    q.rule_name,
    q.dama_dimension,
    q.severity,
    q.source_relation,
    q.source_row_id,
    q.batch_id,
    q.specimen_id,
    q.test_code,
    site.site_sk,
    CAST(
        YEAR(q.detected_at_utc) * 10000 + MONTH(q.detected_at_utc) * 100 + DAY(q.detected_at_utc)
        AS INT
    ) AS date_sk,
    q.payload,
    q.detected_at_utc
FROM {{ source('audit', 'quarantine') }} AS q
LEFT JOIN {{ ref('dqa_specimen') }} AS s
    ON s.specimen_id = q.specimen_id
LEFT JOIN {{ ref('dim_site') }} AS site
    ON site.site_code = s.site_code
    AND s.received_at_utc >= site.valid_from
    AND (site.valid_to IS NULL OR s.received_at_utc < site.valid_to)
{% if is_incremental() %}
WHERE NOT EXISTS (
    SELECT 1
    FROM {{ this }} AS t
    WHERE t.rule_name = q.rule_name
        AND t.source_relation = q.source_relation
        AND t.source_row_id = q.source_row_id
)
{% endif %}
