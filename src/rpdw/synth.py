"""Deterministic synthetic multi-site pathology generator. All data is synthetic.

Emits one CSV per raw payload table plus a deterministic batch manifest. The same
seed reproduces byte-identical files; there is no wall-clock, no global random state
and no platform-dependent newline. Defect injection is a later, opt-in layer.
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

WINDOW_START = datetime(2026, 1, 1)
WINDOW_END = datetime(2026, 7, 1)
VERSION_MIDPOINT = datetime(2026, 4, 1)
DEFAULT_SEED = 20261218
DEFAULT_SPECIMENS = 2000
INCOMPLETE_FRACTION = 0.15
# Default-scale ceiling that keeps the loaded star far inside the 10 GB Express cap;
# stage 12 monitors the actual database size against the cap.
VOLUME_BUDGET_BYTES = 512 * 1024 * 1024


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

# Output schema mirrors the raw landing contract (0002_raw_payload.RAW_TABLES); a
# contract test pins the two together so drift fails loudly.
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


def _event_rows(
    seed: int, specimens: int
) -> tuple[list[dict[str, str | None]], list[dict[str, str | None]]]:
    rng = random.Random(seed)
    site_codes = sorted({s.site_code for s in SITE_VERSIONS})
    panel_codes = sorted({p.panel_code for p in PANEL_VERSIONS})
    type_codes = sorted({t.specimen_type_code for t in SPECIMEN_TYPES})
    window_seconds = int((WINDOW_END - WINDOW_START).total_seconds())
    specimen_rows: list[dict[str, str | None]] = []
    result_rows: list[dict[str, str | None]] = []
    for index in range(1, specimens + 1):
        specimen_id = f"S{index:07d}"
        site = rng.choice(site_codes)
        panel = rng.choice(panel_codes)
        specimen_type = rng.choice(type_codes)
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


def _write_csv(path: Path, columns: tuple[str, ...], rows: Sequence[dict[str, str | None]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(seed: int, specimens: int, out_dir: Path) -> dict[str, object]:
    """Write the synthetic CSVs and a deterministic manifest; return the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: dict[str, list[dict[str, str | None]]] = dict(_dimension_rows())
    specimen_rows, result_rows = _event_rows(seed, specimens)
    rows["specimen"] = specimen_rows
    rows["result"] = result_rows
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
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic pathology data (no PHI).")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--specimens", type=int, default=DEFAULT_SPECIMENS)
    parser.add_argument("--out", type=Path, default=Path("data/synthetic"))
    args = parser.parse_args(argv)
    manifest = generate(int(args.seed), int(args.specimens), Path(args.out))
    print(
        f"seed={manifest['seed']} specimens={manifest['specimens']} "
        f"rows={manifest['total_row_count']} bytes={manifest['total_bytes']} out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
