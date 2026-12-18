{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='site_sk',
    merge_update_columns=['site_name', 'region_sk', 'valid_to', 'is_current']
) }}

WITH versions AS (
    SELECT
        site_code,
        site_name,
        region_code,
        valid_from_utc,
        LEAD(valid_from_utc) OVER (
            PARTITION BY site_code ORDER BY valid_from_utc
        ) AS next_valid_from
    FROM {{ ref('stg_site') }}
)
SELECT
    {{ sha256_sk(["site_code", "CONVERT(VARCHAR(33), valid_from_utc, 126)"]) }} AS site_sk,
    site_code,
    site_name,
    {{ sha256_sk(["region_code"]) }} AS region_sk,
    valid_from_utc AS valid_from,
    next_valid_from AS valid_to,
    CAST(CASE WHEN next_valid_from IS NULL THEN 1 ELSE 0 END AS BIT) AS is_current
FROM versions
