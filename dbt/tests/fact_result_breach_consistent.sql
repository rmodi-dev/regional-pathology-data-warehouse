SELECT result_sk
FROM {{ ref('fact_result') }}
WHERE receipt_to_result_target_minutes IS NULL
   OR receipt_to_authorise_target_minutes IS NULL
   OR result_to_report_target_minutes IS NULL
   OR (receipt_to_result_minutes IS NULL AND receipt_to_result_breach IS NOT NULL)
   OR (receipt_to_result_minutes IS NOT NULL AND receipt_to_result_breach IS NULL)
   OR (receipt_to_result_breach = 1
       AND receipt_to_result_minutes <= receipt_to_result_target_minutes)
   OR (receipt_to_result_breach = 0
       AND receipt_to_result_minutes > receipt_to_result_target_minutes)
   OR (receipt_to_authorise_minutes IS NULL AND receipt_to_authorise_breach IS NOT NULL)
   OR (receipt_to_authorise_minutes IS NOT NULL AND receipt_to_authorise_breach IS NULL)
   OR (receipt_to_authorise_breach = 1
       AND receipt_to_authorise_minutes <= receipt_to_authorise_target_minutes)
   OR (receipt_to_authorise_breach = 0
       AND receipt_to_authorise_minutes > receipt_to_authorise_target_minutes)
   OR (result_to_report_minutes IS NULL AND result_to_report_breach IS NOT NULL)
   OR (result_to_report_minutes IS NOT NULL AND result_to_report_breach IS NULL)
   OR (result_to_report_breach = 1
       AND result_to_report_minutes <= result_to_report_target_minutes)
   OR (result_to_report_breach = 0
       AND result_to_report_minutes > result_to_report_target_minutes)
