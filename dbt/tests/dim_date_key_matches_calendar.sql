SELECT date_sk, calendar_date
FROM {{ ref('dim_date') }}
WHERE date_sk <> YEAR(calendar_date) * 10000 + MONTH(calendar_date) * 100 + DAY(calendar_date)
