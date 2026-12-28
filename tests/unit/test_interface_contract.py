"""Contract checks for the synthetic interface estate. All data is synthetic."""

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


def test_messages_carry_native_acknowledgements_on_known_channels(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path, defects=True)
    with (tmp_path / "interface_channel.csv").open(encoding="utf-8", newline="") as handle:
        channels = {row["channel_code"]: row for row in csv.DictReader(handle)}
    with (tmp_path / "interface_message.csv").open(encoding="utf-8", newline="") as handle:
        messages = list(csv.DictReader(handle))
    assert messages
    seen: set[str] = set()
    for row in messages:
        assert row["message_id"] not in seen
        seen.add(row["message_id"])
        channel = channels[row["channel_code"]]
        protocol = channel["protocol"]
        if row["message_type"] == synth.RECONNECT_TYPE:
            # A reconnect is a channel event: no observation, no acknowledgement.
            assert row["specimen_id"] == ""
            assert row["test_code"] == ""
            assert row["ack_code"] == ""
            assert row["ack_at_utc"] == ""
            continue
        assert row["message_type"] == synth.MESSAGE_TYPES[protocol][channel["direction"]]
        assert row["specimen_id"]
        if row["ack_code"]:
            assert row["ack_code"] in synth.ACK_TOKENS[protocol].values()
            assert row["ack_at_utc"] >= row["sent_at_utc"]
        else:
            # No response: the acknowledgement timestamp is empty, never invented.
            assert row["ack_at_utc"] == ""


def test_uploads_reference_the_result_they_carried(tmp_path: Path) -> None:
    synth.generate(synth.DEFAULT_SEED, synth.DEFAULT_SPECIMENS, tmp_path, defects=True)
    with (tmp_path / "interface_channel.csv").open(encoding="utf-8", newline="") as handle:
        directions = {row["channel_code"]: row["direction"] for row in csv.DictReader(handle)}
    with (tmp_path / "result.csv").open(encoding="utf-8", newline="") as handle:
        results = {(row["specimen_id"], row["test_code"]) for row in csv.DictReader(handle)}
    with (tmp_path / "interface_message.csv").open(encoding="utf-8", newline="") as handle:
        messages = list(csv.DictReader(handle))
    uploads = [
        row
        for row in messages
        if row["message_type"] != synth.RECONNECT_TYPE
        and directions[row["channel_code"]] == "INSTRUMENT_TO_LIS"
    ]
    assert uploads
    for row in uploads:
        assert (row["specimen_id"], row["test_code"]) in results
    reconnects = [row for row in messages if row["message_type"] == synth.RECONNECT_TYPE]
    assert {row["channel_code"] for row in reconnects} == set(directions)
