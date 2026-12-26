"""Contract checks for spoke-to-hub referral generation. All data is synthetic."""

from __future__ import annotations

import csv
from pathlib import Path

from rpdw import synth


def test_referrals_route_spoke_to_hub_and_precede_receipt(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path)
    with (tmp_path / "specimen.csv").open(encoding="utf-8", newline="") as handle:
        specimens = {row["specimen_id"]: row for row in csv.DictReader(handle)}
    with (tmp_path / "referral.csv").open(encoding="utf-8", newline="") as handle:
        referrals = list(csv.DictReader(handle))
    assert referrals
    hubs = set(synth.HUB_SITES)
    seen: set[str] = set()
    for row in referrals:
        assert row["referral_id"] not in seen
        seen.add(row["referral_id"])
        assert row["performing_site_code"] in hubs
        assert row["referring_site_code"] not in hubs
        assert row["referring_site_code"] != row["performing_site_code"]
        specimen = specimens[row["specimen_id"]]
        assert row["performing_site_code"] == specimen["site_code"]
        assert row["received_at_utc"] == specimen["received_at_utc"]
        assert row["dispatched_at_utc"] < row["received_at_utc"]
