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
    q.payload,
    q.detected_at_utc
FROM {{ source('audit', 'quarantine') }} AS q
{% if is_incremental() %}
WHERE NOT EXISTS (
    SELECT 1
    FROM {{ this }} AS t
    WHERE t.rule_name = q.rule_name
        AND t.source_relation = q.source_relation
        AND t.source_row_id = q.source_row_id
)
{% endif %}
