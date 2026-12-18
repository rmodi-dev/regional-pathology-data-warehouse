WITH l0 AS (
    SELECT 1 AS n UNION ALL SELECT 1 UNION ALL SELECT 1 UNION ALL SELECT 1 UNION ALL SELECT 1
    UNION ALL SELECT 1 UNION ALL SELECT 1 UNION ALL SELECT 1 UNION ALL SELECT 1 UNION ALL SELECT 1
),
l1 AS (SELECT a.n FROM l0 AS a CROSS JOIN l0 AS b),
l2 AS (SELECT a.n FROM l1 AS a CROSS JOIN l1 AS b),
nums AS (
    SELECT TOP (
        DATEDIFF(
            DAY,
            CAST('{{ var("date_spine_start") }}' AS DATE),
            CAST('{{ var("date_spine_end") }}' AS DATE)
        ) + 1
    )
        ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS offset_days
    FROM l2
),
dates AS (
    SELECT DATEADD(DAY, offset_days, CAST('{{ var("date_spine_start") }}' AS DATE)) AS calendar_date
    FROM nums
)
SELECT
    CAST(YEAR(calendar_date) * 10000 + MONTH(calendar_date) * 100 + DAY(calendar_date) AS INT) AS date_sk,
    calendar_date,
    CAST(YEAR(calendar_date) AS SMALLINT) AS calendar_year,
    CAST(MONTH(calendar_date) AS SMALLINT) AS calendar_month,
    CAST(DAY(calendar_date) AS SMALLINT) AS calendar_day,
    -- 1900-01-01 was a Monday; this ISO weekday is independent of DATEFIRST.
    CAST((DATEDIFF(DAY, CAST('19000101' AS DATE), calendar_date) % 7) + 1 AS SMALLINT) AS iso_weekday,
    -- CHOOSE is independent of the session language, unlike DATENAME(MONTH, ...).
    CAST(CHOOSE(
        MONTH(calendar_date),
        'January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'
    ) AS NVARCHAR(20)) AS month_name
FROM dates
