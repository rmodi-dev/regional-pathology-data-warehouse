WITH ordered AS (
    SELECT
        site_code,
        valid_from,
        valid_to,
        LEAD(valid_from) OVER (PARTITION BY site_code ORDER BY valid_from) AS next_valid_from
    FROM {{ ref('dim_site') }}
)
SELECT site_code, valid_from, valid_to, next_valid_from
FROM ordered
WHERE (next_valid_from IS NOT NULL AND (valid_to IS NULL OR valid_to <> next_valid_from))
   OR (next_valid_from IS NULL AND valid_to IS NOT NULL)
