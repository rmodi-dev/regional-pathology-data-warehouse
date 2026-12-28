"""Deterministic synthetic multi-site pathology generator. All data is synthetic.

Emits one CSV per raw payload table plus a deterministic batch manifest. The same
seed reproduces byte-identical files; there is no wall-clock, no global random state
and no platform-dependent newline. Defect injection is opt-in; the default is clean.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from rpdw.domain import valid_specimen_types

WINDOW_START = datetime(2026, 1, 1)
WINDOW_END = datetime(2026, 7, 1)
VERSION_MIDPOINT = datetime(2026, 4, 1)
DEFAULT_SEED = 20261218
DEFAULT_SPECIMENS = 2000
INCOMPLETE_FRACTION = 0.15
# Default-scale ceiling that keeps the loaded star far inside the 10 GB Express cap;
# stage 12 monitors the actual database size against the cap.
VOLUME_BUDGET_BYTES = 512 * 1024 * 1024

# Opt-in defect injection (5B): fixed counts per class, each targeting a distinct
# specimen, so the committed expected-defects manifest reconciles exactly. The defect
# stream is a separate RNG keyed by the seed; the clean path is byte-identical.
DEFECT_COUNTS: dict[str, int] = {
    "missing_test_code": 12,
    "invalid_timestamp": 10,
    "negative_turnaround": 8,
    "duplicate_result": 9,
    "unknown_site": 6,
    "over_length_code": 5,
    "invalid_specimen_for_panel": 6,
}
DEFECT_DIMENSIONS: dict[str, str] = {
    "missing_test_code": "completeness",
    "invalid_timestamp": "validity",
    "negative_turnaround": "accuracy",
    "duplicate_result": "uniqueness",
    "unknown_site": "consistency",
    "over_length_code": "validity",
    "invalid_specimen_for_panel": "validity",
}
TOTAL_DEFECTS = sum(DEFECT_COUNTS.values())
MIN_DEFECT_SPECIMENS = 100
UNKNOWN_SITE_CODE = "SITE-XX"
OVER_LENGTH_TYPE_CODE = "SERUM-TYPE-OVER-LENGTH-CODE"
INVALID_TIMESTAMP = "INVALID"


class Region(NamedTuple):
    region_code: str
    region_name: str


class SiteVersion(NamedTuple):
    site_code: str
    site_name: str
    region_code: str
    valid_from: datetime


class SpecimenType(NamedTuple):
    specimen_type_code: str
    specimen_type_name: str


class Test(NamedTuple):
    test_code: str
    test_name: str
    unit: str


class PanelVersion(NamedTuple):
    panel_code: str
    panel_name: str
    valid_from: datetime
    members: tuple[str, ...]


class InstrumentKind(NamedTuple):
    """One analyser class: its code suffix, label, model and interface protocol."""

    kind_code: str
    label: str
    analyser_model: str
    protocol: str
    endpoint: str


REGIONS: tuple[Region, ...] = (
    Region("REG-N", "Northern Region"),
    Region("REG-S", "Southern Region"),
)
SITE_VERSIONS: tuple[SiteVersion, ...] = (
    SiteVersion("SITE-N1", "Northside Pathology", "REG-N", WINDOW_START),
    SiteVersion("SITE-N1", "Northside Regional Pathology", "REG-N", VERSION_MIDPOINT),
    SiteVersion("SITE-N2", "Harbourview Laboratory", "REG-N", WINDOW_START),
    SiteVersion("SITE-S1", "Central Plains Pathology", "REG-S", WINDOW_START),
    SiteVersion("SITE-S1", "Central Plains Regional Laboratory", "REG-S", VERSION_MIDPOINT),
    SiteVersion("SITE-S2", "Riverbank Laboratory", "REG-S", WINDOW_START),
)
# Hub-and-spoke routing policy (D95): the two regional sites perform referred work,
# the others refer. Declared as policy, not inferred from the site names.
HUB_SITES: tuple[str, ...] = ("SITE-N1", "SITE-S1")
REFERRAL_FRACTION = 0.25
# Interface estate (D101): one analyser of each kind per site. Models and endpoints
# are declared synthetic; no real vendor or registered port assignment is implied.
INSTRUMENT_KINDS: tuple[InstrumentKind, ...] = (
    InstrumentKind(
        "HAEM",
        "Haematology Analyser",
        "Haematology Analyser H60",
        "ASTM",
        "lis-middleware:5000",
    ),
    InstrumentKind(
        "CHEM",
        "Clinical Chemistry Analyser",
        "Clinical Chemistry Analyser C80",
        "HL7v2",
        "lis-middleware:2575",
    ),
)
CHANNEL_DIRECTIONS: tuple[str, ...] = ("INSTRUMENT_TO_LIS", "LIS_TO_INSTRUMENT")
# Which analyser performs which panel, and the protocol-native tokens the message log
# lands. Normalising acknowledgements into an outcome is a core concern (D102).
PANEL_INSTRUMENT_KIND: dict[str, str] = {"FBC": "HAEM", "EUC": "CHEM", "BMP": "CHEM"}
MESSAGE_TYPES: dict[str, dict[str, str]] = {
    "HL7v2": {"INSTRUMENT_TO_LIS": "ORU^R01", "LIS_TO_INSTRUMENT": "ORM^O01"},
    "ASTM": {"INSTRUMENT_TO_LIS": "RESULT", "LIS_TO_INSTRUMENT": "ORDER"},
}
ACK_TOKENS: dict[str, dict[str, str]] = {
    "HL7v2": {"ACCEPT": "AA", "ERROR": "AE", "REJECT": "AR"},
    "ASTM": {"ACCEPT": "ACK", "ERROR": "NAK", "REJECT": "NAK"},
}
# Cumulative thresholds; anything above the last is an unanswered message.
MESSAGE_OUTCOME_THRESHOLDS: tuple[tuple[str, float], ...] = (
    ("ACCEPT", 0.955),
    ("ERROR", 0.975),
    ("REJECT", 0.990),
)
# A reconnect is a channel event, not a message that expects a reply. One per channel
# at a fixed offset from the window open, so it needs no RNG and perturbs nothing.
RECONNECT_TYPE = "RECONNECT"
RECONNECT_OFFSET_MINUTES = 5
SPECIMEN_TYPES: tuple[SpecimenType, ...] = (
    SpecimenType("SER", "Serum"),
    SpecimenType("PLA", "Plasma"),
    SpecimenType("WB", "Whole Blood"),
    SpecimenType("UR", "Urine"),
)
TESTS: tuple[Test, ...] = (
    Test("HB", "Haemoglobin", "g/L"),
    Test("WBC", "White Cell Count", "10^9/L"),
    Test("PLT", "Platelet Count", "10^9/L"),
    Test("NA", "Sodium", "mmol/L"),
    Test("K", "Potassium", "mmol/L"),
    Test("CRE", "Creatinine", "umol/L"),
    Test("GLU", "Glucose", "mmol/L"),
    Test("CRP", "C-Reactive Protein", "mg/L"),
)
PANEL_VERSIONS: tuple[PanelVersion, ...] = (
    PanelVersion("FBC", "Full Blood Count", WINDOW_START, ("HB", "PLT", "WBC")),
    PanelVersion("EUC", "Electrolytes", WINDOW_START, ("CRE", "K", "NA")),
    PanelVersion("BMP", "Basic Metabolic Panel", WINDOW_START, ("GLU", "K", "NA")),
    PanelVersion(
        "BMP", "Basic Metabolic Panel", VERSION_MIDPOINT, ("CRE", "CRP", "GLU", "K", "NA")
    ),
)

# Output schema mirrors the raw landing contract (newest revision declaring
# RAW_TABLES); a contract test pins the two together so drift fails loudly.
OUTPUT_COLUMNS: dict[str, tuple[str, ...]] = {
    "region": ("region_code", "region_name"),
    "site": ("site_code", "site_name", "region_code", "valid_from_utc"),
    "specimen_type": ("specimen_type_code", "specimen_type_name"),
    "test": ("test_code", "test_name", "unit"),
    "test_panel": ("panel_code", "panel_name", "valid_from_utc"),
    "panel_member": ("panel_code", "panel_valid_from_utc", "test_code"),
    "specimen": ("specimen_id", "site_code", "panel_code", "specimen_type_code", "received_at_utc"),
    "result": (
        "specimen_id",
        "test_code",
        "resulted_at_utc",
        "authorised_at_utc",
        "reported_at_utc",
    ),
    "referral": (
        "referral_id",
        "specimen_id",
        "referring_site_code",
        "performing_site_code",
        "dispatched_at_utc",
        "received_at_utc",
    ),
    "instrument": (
        "instrument_code",
        "site_code",
        "instrument_name",
        "analyser_model",
        "protocol",
    ),
    "interface_channel": (
        "channel_code",
        "instrument_code",
        "protocol",
        "direction",
        "endpoint",
        "established_at_utc",
    ),
    "interface_message": (
        "message_id",
        "channel_code",
        "message_type",
        "specimen_id",
        "test_code",
        "sent_at_utc",
        "ack_code",
        "ack_at_utc",
    ),
}


def _fmt(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def _active_panel(panel_code: str, at: datetime) -> PanelVersion:
    versions = [p for p in PANEL_VERSIONS if p.panel_code == panel_code and p.valid_from <= at]
    return max(versions, key=lambda p: p.valid_from)


def _dimension_rows() -> dict[str, list[dict[str, str | None]]]:
    return {
        "region": [{"region_code": r.region_code, "region_name": r.region_name} for r in REGIONS],
        "site": [
            {
                "site_code": s.site_code,
                "site_name": s.site_name,
                "region_code": s.region_code,
                "valid_from_utc": _fmt(s.valid_from),
            }
            for s in SITE_VERSIONS
        ],
        "specimen_type": [
            {"specimen_type_code": t.specimen_type_code, "specimen_type_name": t.specimen_type_name}
            for t in SPECIMEN_TYPES
        ],
        "test": [
            {"test_code": t.test_code, "test_name": t.test_name, "unit": t.unit} for t in TESTS
        ],
        "test_panel": [
            {
                "panel_code": p.panel_code,
                "panel_name": p.panel_name,
                "valid_from_utc": _fmt(p.valid_from),
            }
            for p in PANEL_VERSIONS
        ],
        "panel_member": [
            {"panel_code": p.panel_code, "panel_valid_from_utc": _fmt(p.valid_from), "test_code": m}
            for p in PANEL_VERSIONS
            for m in p.members
        ],
    }


def _topology_rows() -> dict[str, list[dict[str, str | None]]]:
    """Instruments and channels, derived from the site list without any RNG.

    Topology is reference data, so it is deterministic by construction and leaves
    every observation stream untouched. Channels are established at the window open;
    the dynamics live in the message log, not here (D101).
    """
    instruments: list[dict[str, str | None]] = []
    channels: list[dict[str, str | None]] = []
    for site in sorted({s.site_code for s in SITE_VERSIONS}):
        for kind in INSTRUMENT_KINDS:
            code = f"{site}-{kind.kind_code}"
            instruments.append(
                {
                    "instrument_code": code,
                    "site_code": site,
                    "instrument_name": f"{kind.label} at {site}",
                    "analyser_model": kind.analyser_model,
                    "protocol": kind.protocol,
                }
            )
            for direction in CHANNEL_DIRECTIONS:
                suffix = "OUT" if direction == "INSTRUMENT_TO_LIS" else "IN"
                channels.append(
                    {
                        "channel_code": f"{code}-{suffix}",
                        "instrument_code": code,
                        "protocol": kind.protocol,
                        "direction": direction,
                        "endpoint": kind.endpoint,
                        "established_at_utc": _fmt(WINDOW_START),
                    }
                )
    return {"instrument": instruments, "interface_channel": channels}


def _event_rows(
    seed: int, specimens: int
) -> tuple[list[dict[str, str | None]], list[dict[str, str | None]]]:
    rng = random.Random(seed)
    site_codes = sorted({s.site_code for s in SITE_VERSIONS})
    panel_codes = sorted({p.panel_code for p in PANEL_VERSIONS})
    window_seconds = int((WINDOW_END - WINDOW_START).total_seconds())
    specimen_rows: list[dict[str, str | None]] = []
    result_rows: list[dict[str, str | None]] = []
    for index in range(1, specimens + 1):
        specimen_id = f"S{index:07d}"
        site = rng.choice(site_codes)
        panel = rng.choice(panel_codes)
        # DOM-1: the specimen type is drawn from the panel's permitted set, never the
        # whole vocabulary. An FBC on serum or an EUC on whole blood is not possible.
        specimen_type = rng.choice(valid_specimen_types(panel))
        received = WINDOW_START + timedelta(seconds=rng.randrange(window_seconds))
        specimen_rows.append(
            {
                "specimen_id": specimen_id,
                "site_code": site,
                "panel_code": panel,
                "specimen_type_code": specimen_type,
                "received_at_utc": _fmt(received),
            }
        )
        for test_code in _active_panel(panel, received).members:
            resulted = received + timedelta(minutes=rng.randrange(30, 241))
            authorised: datetime | None
            reported: datetime | None
            if rng.random() < INCOMPLETE_FRACTION:
                authorised, reported = None, None
            else:
                authorised = resulted + timedelta(minutes=rng.randrange(5, 121))
                reported = authorised + timedelta(minutes=rng.randrange(5, 181))
            result_rows.append(
                {
                    "specimen_id": specimen_id,
                    "test_code": test_code,
                    "resulted_at_utc": _fmt(resulted),
                    "authorised_at_utc": _fmt(authorised) if authorised else None,
                    "reported_at_utc": _fmt(reported) if reported else None,
                }
            )
    return specimen_rows, result_rows


def _referral_rows(
    seed: int, specimen_rows: list[dict[str, str | None]]
) -> list[dict[str, str | None]]:
    """Spoke-to-hub referrals for specimens already received at a hub.

    A separate RNG keyed by the seed leaves the specimen and result stream untouched,
    so the defect manifest and the turnaround baseline hold. Only specimens whose
    landed site is a hub are referred, so a referral never disagrees with the specimen
    it names. Transport minutes are derived downstream, never emitted (D95).
    """
    rng = random.Random(f"referrals:{seed}")
    spokes = sorted({s.site_code for s in SITE_VERSIONS} - set(HUB_SITES))
    rows: list[dict[str, str | None]] = []
    for specimen in specimen_rows:
        performing = specimen["site_code"]
        if performing not in HUB_SITES:
            continue
        if rng.random() >= REFERRAL_FRACTION:
            continue
        specimen_id = specimen["specimen_id"]
        received_raw = specimen["received_at_utc"]
        assert specimen_id is not None and received_raw is not None
        received = datetime.strptime(received_raw, "%Y-%m-%dT%H:%M:%S")
        dispatched = received - timedelta(minutes=rng.randrange(30, 181))
        rows.append(
            {
                "referral_id": f"R{len(rows) + 1:07d}",
                "specimen_id": specimen_id,
                "referring_site_code": rng.choice(spokes),
                "performing_site_code": performing,
                "dispatched_at_utc": _fmt(dispatched),
                "received_at_utc": _fmt(received),
            }
        )
    return rows


def _message_rows(
    seed: int,
    specimen_rows: list[dict[str, str | None]],
    result_rows: list[dict[str, str | None]],
) -> list[dict[str, str | None]]:
    """Orders, result uploads and channel reconnects.

    A separate RNG keyed by the seed leaves the observation streams untouched. Each
    message names the observation it carried, so a result is joinable to its upload.
    Two deliberate skips: a specimen whose site has no instrument, and a result line
    whose resulted timestamp does not parse. A reconnect names no observation and
    expects no acknowledgement (D102, D108).
    """
    rng = random.Random(f"interface:{seed}")
    kinds = {kind.kind_code: kind for kind in INSTRUMENT_KINDS}
    sites = {s.site_code for s in SITE_VERSIONS}
    specimens = {row["specimen_id"]: row for row in specimen_rows}
    rows: list[dict[str, str | None]] = []

    def emit(
        site: str,
        panel: str,
        direction: str,
        sent: datetime,
        specimen_id: str,
        test_code: str,
    ) -> None:
        kind = kinds[PANEL_INSTRUMENT_KIND[panel]]
        suffix = "OUT" if direction == "INSTRUMENT_TO_LIS" else "IN"
        draw = rng.random()
        outcome = "TIMEOUT"
        for name, threshold in MESSAGE_OUTCOME_THRESHOLDS:
            if draw < threshold:
                outcome = name
                break
        token = ACK_TOKENS[kind.protocol].get(outcome, "")
        acked = sent + timedelta(seconds=rng.randrange(1, 31)) if token else None
        rows.append(
            {
                "message_id": f"M{len(rows) + 1:08d}",
                "channel_code": f"{site}-{kind.kind_code}-{suffix}",
                "message_type": MESSAGE_TYPES[kind.protocol][direction],
                "specimen_id": specimen_id,
                "test_code": test_code,
                "sent_at_utc": _fmt(sent),
                "ack_code": token,
                "ack_at_utc": _fmt(acked) if acked else "",
            }
        )

    for specimen in specimen_rows:
        site = specimen["site_code"]
        panel = specimen["panel_code"]
        received_raw = specimen["received_at_utc"]
        specimen_id = specimen["specimen_id"]
        if site is None or site not in sites or panel is None or received_raw is None:
            continue
        assert specimen_id is not None
        received = datetime.strptime(received_raw, "%Y-%m-%dT%H:%M:%S")
        sent = received - timedelta(minutes=rng.randrange(10, 121))
        emit(site, panel, "LIS_TO_INSTRUMENT", sent, specimen_id, "")

    for result in result_rows:
        specimen = specimens.get(result["specimen_id"])
        resulted_raw = result["resulted_at_utc"]
        if specimen is None or resulted_raw is None:
            continue
        site = specimen["site_code"]
        panel = specimen["panel_code"]
        if site is None or site not in sites or panel is None:
            continue
        try:
            resulted = datetime.strptime(resulted_raw, "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
        sent = resulted + timedelta(minutes=rng.randrange(0, 5))
        specimen_id = specimen["specimen_id"]
        test_code = result["test_code"]
        assert specimen_id is not None and test_code is not None
        emit(site, panel, "INSTRUMENT_TO_LIS", sent, specimen_id, test_code)

    reconnect_at = WINDOW_START + timedelta(minutes=RECONNECT_OFFSET_MINUTES)
    for site in sorted(sites):
        for kind in INSTRUMENT_KINDS:
            for direction in CHANNEL_DIRECTIONS:
                suffix = "OUT" if direction == "INSTRUMENT_TO_LIS" else "IN"
                rows.append(
                    {
                        "message_id": f"M{len(rows) + 1:08d}",
                        "channel_code": f"{site}-{kind.kind_code}-{suffix}",
                        "message_type": RECONNECT_TYPE,
                        "specimen_id": "",
                        "test_code": "",
                        "sent_at_utc": _fmt(reconnect_at),
                        "ack_code": "",
                        "ack_at_utc": "",
                    }
                )
    return rows


def _write_csv(path: Path, columns: tuple[str, ...], rows: Sequence[dict[str, str | None]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _inject_defects(
    seed: int,
    specimen_rows: list[dict[str, str | None]],
    result_rows: list[dict[str, str | None]],
) -> dict[str, object]:
    """Mutate rows in place with a deterministic, labelled defect set; return the report."""
    if len(specimen_rows) < MIN_DEFECT_SPECIMENS:
        raise ValueError(f"defect injection needs at least {MIN_DEFECT_SPECIMENS} specimens")
    rng = random.Random(f"defects:{seed}")
    vocabulary = sorted({t.specimen_type_code for t in SPECIMEN_TYPES})
    first_result: dict[str, int] = {}
    for index, row in enumerate(result_rows):
        specimen_id = row["specimen_id"]
        if specimen_id is not None and specimen_id not in first_result:
            first_result[specimen_id] = index
    chosen_specimens = rng.sample(range(len(specimen_rows)), TOTAL_DEFECTS)
    classes: list[dict[str, object]] = []
    cursor = 0
    for name, count in DEFECT_COUNTS.items():
        start = cursor
        cursor += count
        targets: list[dict[str, str]] = []
        for spec_index in chosen_specimens[start:cursor]:
            specimen = specimen_rows[spec_index]
            specimen_id = specimen["specimen_id"]
            assert specimen_id is not None
            if name == "unknown_site":
                specimen["site_code"] = UNKNOWN_SITE_CODE
                targets.append({"specimen_id": specimen_id})
                continue
            if name == "over_length_code":
                specimen["specimen_type_code"] = OVER_LENGTH_TYPE_CODE
                targets.append({"specimen_id": specimen_id})
                continue
            if name == "invalid_specimen_for_panel":
                panel = specimen["panel_code"]
                assert panel is not None
                permitted = set(valid_specimen_types(panel))
                forbidden = [code for code in vocabulary if code not in permitted]
                specimen["specimen_type_code"] = rng.choice(forbidden)
                targets.append({"specimen_id": specimen_id})
                continue
            row = result_rows[first_result[specimen_id]]
            test_code = row["test_code"]
            assert test_code is not None
            targets.append({"specimen_id": specimen_id, "test_code": test_code})
            if name == "missing_test_code":
                row["test_code"] = ""
            elif name == "invalid_timestamp":
                row["resulted_at_utc"] = INVALID_TIMESTAMP
            elif name == "negative_turnaround":
                received_raw = specimen["received_at_utc"]
                assert received_raw is not None
                received = datetime.strptime(received_raw, "%Y-%m-%dT%H:%M:%S")
                row["resulted_at_utc"] = _fmt(received - timedelta(minutes=rng.randrange(5, 61)))
            elif name == "duplicate_result":
                result_rows.append(dict(row))
        targets.sort(key=lambda t: (t["specimen_id"], t.get("test_code", "")))
        classes.append(
            {
                "class": name,
                "dama_dimension": DEFECT_DIMENSIONS[name],
                "count": count,
                "targets": targets,
            }
        )
    return {
        "seed": seed,
        "specimens": len(specimen_rows),
        "classes": classes,
        "total_defects": TOTAL_DEFECTS,
    }


def generate(seed: int, specimens: int, out_dir: Path, defects: bool = False) -> dict[str, object]:
    """Write the synthetic CSVs and a deterministic manifest; return the manifest.

    With ``defects=True`` a deterministic, labelled defect set is injected and a
    ``defects.json`` report is written alongside; the clean path is byte-identical to
    ``defects=False``.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: dict[str, list[dict[str, str | None]]] = dict(_dimension_rows())
    rows.update(_topology_rows())
    specimen_rows, result_rows = _event_rows(seed, specimens)
    rows["specimen"] = specimen_rows
    rows["result"] = result_rows
    defect_report: dict[str, object] | None = None
    if defects:
        defect_report = _inject_defects(seed, specimen_rows, result_rows)
    rows["referral"] = _referral_rows(seed, specimen_rows)
    rows["interface_message"] = _message_rows(seed, specimen_rows, result_rows)
    files: list[dict[str, object]] = []
    total_rows = 0
    total_bytes = 0
    for table, columns in OUTPUT_COLUMNS.items():
        path = out_dir / f"{table}.csv"
        _write_csv(path, columns, rows[table])
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        count = len(rows[table])
        files.append(
            {
                "source_name": table,
                "file": f"{table}.csv",
                "row_count": count,
                "content_sha256": digest,
                "bytes": len(payload),
            }
        )
        total_rows += count
        total_bytes += len(payload)
    manifest: dict[str, object] = {
        "seed": seed,
        "specimens": specimens,
        "window_start": _fmt(WINDOW_START),
        "window_end": _fmt(WINDOW_END),
        "files": files,
        "total_row_count": total_rows,
        "total_bytes": total_bytes,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if defect_report is not None:
        (out_dir / "defects.json").write_text(
            json.dumps(defect_report, indent=2) + "\n", encoding="utf-8"
        )
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic pathology data (no PHI).")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--specimens", type=int, default=DEFAULT_SPECIMENS)
    parser.add_argument("--out", type=Path, default=Path("data/synthetic"))
    parser.add_argument("--defects", action="store_true", help="inject the labelled defect set")
    args = parser.parse_args(argv)
    manifest = generate(
        int(args.seed), int(args.specimens), Path(args.out), defects=bool(args.defects)
    )
    print(
        f"seed={manifest['seed']} specimens={manifest['specimens']} "
        f"rows={manifest['total_row_count']} bytes={manifest['total_bytes']} "
        f"defects={'on' if args.defects else 'off'} out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
