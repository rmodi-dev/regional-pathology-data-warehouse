SELECT panel_sk, test_sk
FROM {{ ref('bridge_panel_test') }}
GROUP BY panel_sk, test_sk
HAVING COUNT(*) > 1
