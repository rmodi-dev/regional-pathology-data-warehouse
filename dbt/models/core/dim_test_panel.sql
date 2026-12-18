{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='panel_sk',
    merge_update_columns=['panel_name', 'valid_to', 'is_current']
) }}

WITH versions AS (
    SELECT
        panel_code,
        panel_name,
        valid_from_utc,
        LEAD(valid_from_utc) OVER (
            PARTITION BY panel_code ORDER BY valid_from_utc
        ) AS next_valid_from
    FROM {{ ref('stg_test_panel') }}
)
SELECT
    {{ sha256_sk(["panel_code", "CONVERT(VARCHAR(33), valid_from_utc, 126)"]) }} AS panel_sk,
    panel_code,
    panel_name,
    valid_from_utc AS valid_from,
    next_valid_from AS valid_to,
    CAST(CASE WHEN next_valid_from IS NULL THEN 1 ELSE 0 END AS BIT) AS is_current
FROM versions
