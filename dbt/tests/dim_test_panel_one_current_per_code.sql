SELECT panel_code
FROM {{ ref('dim_test_panel') }}
GROUP BY panel_code
HAVING SUM(CAST(is_current AS INT)) <> 1
