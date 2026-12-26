SELECT referral_id, transport_minutes
FROM {{ ref('fact_referral') }}
WHERE transport_minutes <= 0
