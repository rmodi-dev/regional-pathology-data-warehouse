-- One row per interface message. Channel, instrument, protocol, direction and the
-- native acknowledgement are degenerate dimensions on an event log, not separate
-- dimensions. site_sk resolves the version true when the message was sent; LEFT so a
-- pre-window order survives with NULL rather than being dropped.
-- NAK maps to FAILURE because ASTM does not distinguish error from reject here (D103).
-- A reconnect expects no acknowledgement, so it is NOT_APPLICABLE rather than TIMEOUT:
-- conflating the two would make an unanswered message indistinguishable from an event
-- that never wanted a reply (D108).
SELECT
    m.message_id,
    m.channel_code,
    c.instrument_code,
    i.site_code,
    site.site_sk,
    c.protocol,
    c.direction,
    m.message_type,
    m.specimen_id,
    m.test_code,
    m.ack_code,
    CASE
        WHEN m.message_type = 'RECONNECT' THEN 'NOT_APPLICABLE'
        WHEN m.ack_code = '' THEN 'TIMEOUT'
        WHEN m.ack_code IN ('AA', 'ACK') THEN 'ACCEPT'
        WHEN m.ack_code = 'AE' THEN 'ERROR'
        WHEN m.ack_code = 'AR' THEN 'REJECT'
        WHEN m.ack_code = 'NAK' THEN 'FAILURE'
        ELSE 'UNKNOWN'
    END AS ack_outcome,
    m.sent_at_utc,
    m.ack_at_utc,
    DATEDIFF(SECOND, m.sent_at_utc, m.ack_at_utc) AS ack_seconds,
    CAST(
        YEAR(m.sent_at_utc) * 10000 + MONTH(m.sent_at_utc) * 100 + DAY(m.sent_at_utc)
        AS INT
    ) AS sent_date_sk,
    m.batch_id
FROM {{ ref('stg_interface_message') }} AS m
INNER JOIN {{ ref('stg_interface_channel') }} AS c
    ON c.channel_code = m.channel_code
INNER JOIN {{ ref('stg_instrument') }} AS i
    ON i.instrument_code = c.instrument_code
LEFT JOIN {{ ref('dim_site') }} AS site
    ON site.site_code = i.site_code
    AND m.sent_at_utc >= site.valid_from
    AND (site.valid_to IS NULL OR m.sent_at_utc < site.valid_to)
