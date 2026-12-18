SELECT
    {{ sha256_sk(["test_code"]) }} AS test_sk,
    test_code,
    test_name,
    unit
FROM {{ ref('stg_test') }}
