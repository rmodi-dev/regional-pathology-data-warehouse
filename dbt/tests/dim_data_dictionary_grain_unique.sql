SELECT relation_name, column_name
FROM {{ ref('dim_data_dictionary') }}
GROUP BY relation_name, column_name
HAVING COUNT(*) > 1
