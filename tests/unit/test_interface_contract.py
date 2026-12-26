"""Contract checks for the synthetic interface topology. All data is synthetic."""

from __future__ import annotations

import csv
from pathlib import Path

from rpdw import synth


def test_every_site_has_both_analysers_and_every_instrument_both_channels(
    tmp_path: Path,
) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path)
    with (tmp_path / "instrument.csv").open(encoding="utf-8", newline="") as handle:
        instruments = list(csv.DictReader(handle))
    with (tmp_path / "interface_channel.csv").open(encoding="utf-8", newline="") as handle:
        channels = list(csv.DictReader(handle))
    sites = {site.site_code for site in synth.SITE_VERSIONS}
    kinds = {kind.kind_code for kind in synth.INSTRUMENT_KINDS}
    assert {
        (row["site_code"], row["instrument_code"].rsplit("-", 1)[1]) for row in instruments
    } == {(site, kind) for site in sites for kind in kinds}
    by_code = {row["instrument_code"]: row for row in instruments}
    assert len(by_code) == len(instruments)
    assert {(row["instrument_code"], row["direction"]) for row in channels} == {
        (code, direction)
        for code in by_code
        for direction in ("INSTRUMENT_TO_LIS", "LIS_TO_INSTRUMENT")
    }
    for row in channels:
        assert row["protocol"] == by_code[row["instrument_code"]]["protocol"]
        assert row["endpoint"]
        assert row["established_at_utc"]
