"""Emit per-site turnaround percentiles as the Stage 9 DAX contract baseline.

Reads the warehouse (never master), computes median and p90 for each interval via
PERCENTILE_CONT, and prints a markdown table at full precision so Stage 9's DAX can
be matched exactly. All data is synthetic.
"""

from __future__ import annotations

from sqlalchemy import create_engine, text

from rpdw.db import WAREHOUSE_DATABASE, engine_url

QUERY = """
SELECT DISTINCT
    s.site_code,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.receipt_to_result_minutes)
        OVER (PARTITION BY s.site_code) AS p50_receipt_to_result,
    PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY f.receipt_to_result_minutes)
        OVER (PARTITION BY s.site_code) AS p90_receipt_to_result,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.receipt_to_authorise_minutes)
        OVER (PARTITION BY s.site_code) AS p50_receipt_to_authorise,
    PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY f.receipt_to_authorise_minutes)
        OVER (PARTITION BY s.site_code) AS p90_receipt_to_authorise,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.result_to_report_minutes)
        OVER (PARTITION BY s.site_code) AS p50_result_to_report,
    PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY f.result_to_report_minutes)
        OVER (PARTITION BY s.site_code) AS p90_result_to_report
FROM core.fact_result AS f
INNER JOIN core.dim_site AS s ON f.site_sk = s.site_sk
ORDER BY s.site_code
"""


def _fmt(value: object) -> str:
    return "NULL" if value is None else str(value)


def main() -> int:
    engine = create_engine(engine_url(WAREHOUSE_DATABASE))
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(QUERY)).fetchall()
    finally:
        engine.dispose()
    if not rows:
        print("no turnaround rows in core.fact_result")
        return 1
    print(
        "| site_code | p50_receipt_to_result | p90_receipt_to_result "
        "| p50_receipt_to_authorise | p90_receipt_to_authorise "
        "| p50_result_to_report | p90_result_to_report |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for row in rows:
        cells = [_fmt(row[0])] + [_fmt(row[i]) for i in range(1, 7)]
        print("| " + " | ".join(cells) + " |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
