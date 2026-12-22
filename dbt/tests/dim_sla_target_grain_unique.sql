SELECT panel_code, interval_name
FROM {{ ref('dim_sla_target') }}
GROUP BY panel_code, interval_name
HAVING COUNT(*) > 1
