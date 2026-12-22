"""Declared synthetic turnaround targets per panel and interval. All data is synthetic.

These are illustrative configuration, not a service agreement with any organisation.
They straddle the synthetic workload's distribution so the report shows both
attainment and breach. ADR 0008 records why they are declared here and generated into
a core dimension rather than landed as raw payload.
"""

from __future__ import annotations

from typing import NamedTuple


class Target(NamedTuple):
    """One declared target: a panel, an interval and its ceiling in minutes."""

    panel_code: str
    interval_name: str
    target_minutes: int


TARGETS: tuple[Target, ...] = (
    Target("BMP", "receipt_to_authorise", 240),
    Target("BMP", "receipt_to_result", 180),
    Target("BMP", "result_to_report", 180),
    Target("EUC", "receipt_to_authorise", 210),
    Target("EUC", "receipt_to_result", 150),
    Target("EUC", "result_to_report", 180),
    Target("FBC", "receipt_to_authorise", 210),
    Target("FBC", "receipt_to_result", 150),
    Target("FBC", "result_to_report", 180),
)
