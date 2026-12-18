SELECT
    {{ sha256_sk(["region_code"]) }} AS region_sk,
    region_code,
    region_name
FROM {{ ref('stg_region') }}
