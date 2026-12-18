SELECT specimen_id, test_code
FROM {{ ref('fact_result') }}
GROUP BY specimen_id, test_code
HAVING COUNT(*) > 1
