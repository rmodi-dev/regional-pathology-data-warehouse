SELECT
    {{ sha256_sk(["specimen_type_code"]) }} AS specimen_type_sk,
    specimen_type_code,
    specimen_type_name
FROM {{ ref('stg_specimen_type') }}
