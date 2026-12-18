SELECT COUNT(*) AS row_count
FROM {{ ref('dim_date') }}
HAVING COUNT(*) <> DATEDIFF(
    DAY,
    CAST('{{ var("date_spine_start") }}' AS DATE),
    CAST('{{ var("date_spine_end") }}' AS DATE)
) + 1
