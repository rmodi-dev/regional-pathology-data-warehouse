SELECT DISTINCT
    p.panel_sk,
    t.test_sk
FROM {{ ref('stg_panel_member') }} AS m
INNER JOIN {{ ref('dim_test_panel') }} AS p
    ON p.panel_code = m.panel_code
    AND p.valid_from = m.panel_valid_from_utc
INNER JOIN {{ ref('dim_test') }} AS t
    ON t.test_code = m.test_code
