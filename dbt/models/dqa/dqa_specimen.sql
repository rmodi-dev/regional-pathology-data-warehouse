-- Specimen-grain DQA surface. Specimen-level rules quarantine one row per specimen,
-- so counts reconcile one-to-one with the generator manifest instead of fanning out
-- across that specimen's result lines.
WITH ranked AS (
    SELECT
        raw_row_id, batch_id, specimen_id, site_code, specimen_type_code,
        ROW_NUMBER() OVER (
            PARTITION BY specimen_id ORDER BY batch_id DESC, raw_row_id DESC
        ) AS rn
    FROM {{ source('raw', 'specimen') }}
)
SELECT
    raw_row_id AS source_row_id,
    batch_id,
    specimen_id,
    site_code,
    specimen_type_code,
    LEN(specimen_type_code) AS specimen_type_code_length
FROM ranked
WHERE rn = 1
