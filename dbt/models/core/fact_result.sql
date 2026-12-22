{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='result_sk',
    merge_update_columns=[
        'site_sk', 'panel_sk', 'test_sk', 'specimen_type_sk', 'received_date_sk',
        'batch_id', 'received_at_utc', 'resulted_at_utc', 'authorised_at_utc', 'reported_at_utc',
        'receipt_to_result_minutes', 'receipt_to_authorise_minutes', 'result_to_report_minutes',
        'receipt_to_result_target_minutes', 'receipt_to_authorise_target_minutes',
        'result_to_report_target_minutes',
        'receipt_to_result_breach', 'receipt_to_authorise_breach', 'result_to_report_breach'
    ]
) }}

WITH measured AS (
    SELECT
        {{ sha256_sk(["s.specimen_id", "r.test_code"]) }} AS result_sk,
        s.specimen_id,
        r.test_code,
        site.site_sk,
        panel.panel_sk,
        test.test_sk,
        spec.specimen_type_sk,
        CAST(
            YEAR(s.received_at_utc) * 10000 + MONTH(s.received_at_utc) * 100
            + DAY(s.received_at_utc)
            AS INT
        ) AS received_date_sk,
        r.batch_id,
        s.received_at_utc,
        r.resulted_at_utc,
        r.authorised_at_utc,
        r.reported_at_utc,
        panel.panel_code,
        CASE WHEN s.received_at_utc IS NOT NULL AND r.resulted_at_utc IS NOT NULL
             THEN DATEDIFF(MINUTE, s.received_at_utc, r.resulted_at_utc) ELSE NULL END
            AS receipt_to_result_minutes,
        CASE WHEN s.received_at_utc IS NOT NULL AND r.authorised_at_utc IS NOT NULL
             THEN DATEDIFF(MINUTE, s.received_at_utc, r.authorised_at_utc) ELSE NULL END
            AS receipt_to_authorise_minutes,
        CASE WHEN r.resulted_at_utc IS NOT NULL AND r.reported_at_utc IS NOT NULL
             THEN DATEDIFF(MINUTE, r.resulted_at_utc, r.reported_at_utc) ELSE NULL END
            AS result_to_report_minutes
    FROM {{ ref('stg_specimen') }} AS s
    INNER JOIN {{ ref('stg_result') }} AS r
        ON r.specimen_id = s.specimen_id
    INNER JOIN {{ ref('dim_site') }} AS site
        ON site.site_code = s.site_code
        AND s.received_at_utc >= site.valid_from
        AND (site.valid_to IS NULL OR s.received_at_utc < site.valid_to)
    INNER JOIN {{ ref('dim_test_panel') }} AS panel
        ON panel.panel_code = s.panel_code
        AND s.received_at_utc >= panel.valid_from
        AND (panel.valid_to IS NULL OR s.received_at_utc < panel.valid_to)
    INNER JOIN {{ ref('dim_test') }} AS test
        ON test.test_code = r.test_code
    INNER JOIN {{ ref('dim_specimen_type') }} AS spec
        ON spec.specimen_type_code = s.specimen_type_code
    {% if is_incremental() %}
    WHERE s.batch_id > (SELECT COALESCE(MAX(batch_id), 0) FROM {{ this }})
        OR r.batch_id > (SELECT COALESCE(MAX(batch_id), 0) FROM {{ this }})
    {% endif %}
)
SELECT
    m.result_sk,
    m.specimen_id,
    m.test_code,
    m.site_sk,
    m.panel_sk,
    m.test_sk,
    m.specimen_type_sk,
    m.received_date_sk,
    m.batch_id,
    m.received_at_utc,
    m.resulted_at_utc,
    m.authorised_at_utc,
    m.reported_at_utc,
    m.receipt_to_result_minutes,
    m.receipt_to_authorise_minutes,
    m.result_to_report_minutes,
    r2r.target_minutes AS receipt_to_result_target_minutes,
    r2a.target_minutes AS receipt_to_authorise_target_minutes,
    rep.target_minutes AS result_to_report_target_minutes,
    CASE WHEN m.receipt_to_result_minutes IS NULL THEN NULL
         WHEN m.receipt_to_result_minutes > r2r.target_minutes THEN 1 ELSE 0 END
        AS receipt_to_result_breach,
    CASE WHEN m.receipt_to_authorise_minutes IS NULL THEN NULL
         WHEN m.receipt_to_authorise_minutes > r2a.target_minutes THEN 1 ELSE 0 END
        AS receipt_to_authorise_breach,
    CASE WHEN m.result_to_report_minutes IS NULL THEN NULL
         WHEN m.result_to_report_minutes > rep.target_minutes THEN 1 ELSE 0 END
        AS result_to_report_breach
FROM measured AS m
LEFT JOIN {{ ref('dim_sla_target') }} AS r2r
    ON r2r.panel_code = m.panel_code
    AND r2r.interval_name = 'receipt_to_result'
LEFT JOIN {{ ref('dim_sla_target') }} AS r2a
    ON r2a.panel_code = m.panel_code
    AND r2a.interval_name = 'receipt_to_authorise'
LEFT JOIN {{ ref('dim_sla_target') }} AS rep
    ON rep.panel_code = m.panel_code
    AND rep.interval_name = 'result_to_report'
