{{ config(
    materialized='incremental',
    incremental_strategy='append'
) }}

SELECT
    e.event_id,
    e.occurred_at_utc,
    e.account,
    e.action,
    e.client_address,
    e.detail,
    CAST(
        YEAR(e.occurred_at_utc) * 10000 + MONTH(e.occurred_at_utc) * 100 + DAY(e.occurred_at_utc)
        AS INT
    ) AS event_date_sk
FROM {{ source('audit', 'event') }} AS e
{% if is_incremental() %}
WHERE NOT EXISTS (
    SELECT 1
    FROM {{ this }} AS t
    WHERE t.event_id = e.event_id
)
{% endif %}
