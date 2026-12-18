SELECT site_code
FROM {{ ref('dim_site') }}
GROUP BY site_code
HAVING SUM(CAST(is_current AS INT)) <> 1
