-- One row per referral. Transport minutes are derived here, never landed (D95).
-- Each site key resolves the SCD2 version true at its own timestamp: referring at
-- dispatch, performing at receipt. Both joins are LEFT so an unresolvable site
-- surfaces as a NULL caught by a not_null test, never as a silently dropped row.
-- A dispatch before the first site version leaves referring_site_sk NULL by design.
SELECT
    r.referral_id,
    r.specimen_id,
    referring.site_sk AS referring_site_sk,
    performing.site_sk AS performing_site_sk,
    r.dispatched_at_utc,
    r.received_at_utc,
    DATEDIFF(MINUTE, r.dispatched_at_utc, r.received_at_utc) AS transport_minutes,
    CAST(
        YEAR(r.received_at_utc) * 10000 + MONTH(r.received_at_utc) * 100 + DAY(r.received_at_utc)
        AS INT
    ) AS received_date_sk,
    r.batch_id
FROM {{ ref('stg_referral') }} AS r
LEFT JOIN {{ ref('dim_site') }} AS referring
    ON referring.site_code = r.referring_site_code
    AND r.dispatched_at_utc >= referring.valid_from
    AND (referring.valid_to IS NULL OR r.dispatched_at_utc < referring.valid_to)
LEFT JOIN {{ ref('dim_site') }} AS performing
    ON performing.site_code = r.performing_site_code
    AND r.received_at_utc >= performing.valid_from
    AND (performing.valid_to IS NULL OR r.received_at_utc < performing.valid_to)
