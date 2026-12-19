"""Idempotent raw landing for synthetic batches. All data is synthetic.

Python owns the landing layer; dbt owns staging -> core (ADR 0002). Each source file
becomes one raw.landing_batch row keyed by its content hash, so re-landing identical
content reuses the batch. Payload rows merge on the declared natural keys, so re-runs
produce zero delta. Empty cells become NULL only for *_utc timestamp columns (SQL
Server casts '' to 1900-01-01, not NULL); empty codes stay empty so key matching stays
idempotent and DQA can flag them. Every landed table writes one audit row attributed
to the run (D9); account and client address are derived from the connection.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

import pyodbc

from rpdw import audit
from rpdw.db import WAREHOUSE_DATABASE, connection
from rpdw.synth import OUTPUT_COLUMNS

# The landing grain per raw table; a contract test pins every key column to the
# output schema (which is itself pinned to the Alembic raw contract).
NATURAL_KEYS: dict[str, tuple[str, ...]] = {
    "region": ("region_code",),
    "site": ("site_code", "valid_from_utc"),
    "specimen_type": ("specimen_type_code",),
    "test": ("test_code",),
    "test_panel": ("panel_code", "valid_from_utc"),
    "panel_member": ("panel_code", "panel_valid_from_utc", "test_code"),
    "specimen": ("specimen_id",),
    "result": ("specimen_id", "test_code"),
}


@dataclass(frozen=True)
class SourceFile:
    """One manifest entry: a source table, its file, row count and content hash."""

    source_name: str
    file_name: str
    row_count: int
    content_sha256: str


class _BulkCursor(Protocol):
    """The cursor slice this module uses, fully typed at the boundary (D39, D52).

    pyodbc's own ``executemany`` stub is ``Sequence | Iterator | Generator`` without type
    arguments, which strict mode flags as partially unknown. Casting the cursor to this
    narrow protocol gives the bulk insert a concrete signature without weakening any
    strict rule or suppressing a diagnostic.
    """

    fast_executemany: bool

    def setinputsizes(self, sizes: Sequence[tuple[int, int, int]], /) -> None: ...
    def executemany(self, sql: str, params: Sequence[Sequence[object]], /) -> None: ...
    def close(self) -> None: ...


def map_cell(column: str, value: str) -> str | None:
    """Empty timestamp cells become NULL; every other cell lands as it arrived."""
    if value == "" and column.endswith("_utc"):
        return None
    return value


def load_manifest(input_dir: Path) -> list[SourceFile]:
    """Validate the batch manifest against the files on disk; fail fast on drift."""
    data = cast(
        dict[str, object],
        json.loads((input_dir / "manifest.json").read_text(encoding="utf-8")),
    )
    entries = cast(list[dict[str, object]], data["files"])
    sources: list[SourceFile] = []
    for entry in entries:
        source = SourceFile(
            source_name=str(entry["source_name"]),
            file_name=str(entry["file"]),
            row_count=cast(int, entry["row_count"]),
            content_sha256=str(entry["content_sha256"]),
        )
        if source.source_name not in OUTPUT_COLUMNS:
            raise ValueError(f"unknown source table {source.source_name}")
        path = input_dir / source.file_name
        if hashlib.sha256(path.read_bytes()).hexdigest() != source.content_sha256:
            raise ValueError(f"content hash mismatch for {source.file_name}")
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            columns = tuple(reader.fieldnames or ())
            count = sum(1 for _ in reader)
        if columns != OUTPUT_COLUMNS[source.source_name]:
            raise ValueError(f"column contract mismatch for {source.file_name}")
        if count != source.row_count:
            raise ValueError(f"row count mismatch for {source.file_name}")
        sources.append(source)
    if {s.source_name for s in sources} != set(OUTPUT_COLUMNS):
        raise ValueError("manifest must cover every raw payload table")
    return sources


def _read_rows(path: Path, table: str) -> list[tuple[str | None, ...]]:
    columns = OUTPUT_COLUMNS[table]
    with path.open(encoding="utf-8", newline="") as handle:
        return [tuple(map_cell(c, row[c] or "") for c in columns) for row in csv.DictReader(handle)]


def _ensure_batch(conn: pyodbc.Connection, source: SourceFile) -> int:
    """Reuse the batch for identical content; otherwise insert and return its id."""
    row = conn.execute(
        "SELECT batch_id FROM raw.landing_batch WHERE content_sha256 = ?",
        (source.content_sha256,),
    ).fetchone()
    if row is not None:
        return int(row[0])
    inserted = conn.execute(
        "INSERT INTO raw.landing_batch (source_name, content_sha256, row_count) "
        "OUTPUT INSERTED.batch_id VALUES (?, ?, ?)",
        (source.source_name, source.content_sha256, source.row_count),
    ).fetchone()
    assert inserted is not None
    return int(inserted[0])


def _merge_sql(table: str) -> str:
    """Set-based MERGE on the natural keys; names are module constants, not input."""
    columns = OUTPUT_COLUMNS[table]
    keys = NATURAL_KEYS[table]
    updates = [c for c in columns if c not in keys]
    on_clause = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    set_clause = ", ".join([f"t.{c} = s.{c}" for c in updates] + ["t.batch_id = s.batch_id"])
    insert_cols = ", ".join([*columns, "batch_id"])
    insert_vals = ", ".join(f"s.{c}" for c in [*columns, "batch_id"])
    return (
        f"MERGE raw.{table} AS t USING #{table} AS s ON {on_clause} "
        f"WHEN MATCHED THEN UPDATE SET {set_clause} "
        f"WHEN NOT MATCHED THEN INSERT ({insert_cols}) VALUES ({insert_vals});"
    )


def _merge_rows(
    conn: pyodbc.Connection, table: str, batch_id: int, rows: list[tuple[str | None, ...]]
) -> int:
    """Stage the batch in a temp table, then MERGE it into the raw table in one pass."""
    columns = OUTPUT_COLUMNS[table]
    col_defs = ", ".join(f"{c} NVARCHAR(200) NULL" for c in columns)
    conn.execute(f"CREATE TABLE #{table} ({col_defs}, batch_id BIGINT NOT NULL)")
    if rows:
        cursor = cast(_BulkCursor, conn.cursor())
        try:
            cursor.fast_executemany = True
            cursor.setinputsizes(
                [(pyodbc.SQL_WVARCHAR, 200, 0)] * len(columns) + [(pyodbc.SQL_BIGINT, 0, 0)]
            )
            placeholders = ", ".join("?" for _ in (*columns, "batch_id"))
            cursor.executemany(
                f"INSERT INTO #{table} VALUES ({placeholders})",
                [(*row, batch_id) for row in rows],
            )
        finally:
            cursor.close()
    conn.execute(_merge_sql(table))
    conn.execute(f"DROP TABLE #{table}")
    return len(rows)


def load(input_dir: Path, *, database: str = WAREHOUSE_DATABASE) -> dict[str, int]:
    """Land every manifest file idempotently; return per-table landed row counts."""
    sources = load_manifest(input_dir)
    landed: dict[str, int] = {}
    with connection(database=database, autocommit=False) as conn:
        identity = conn.execute(
            "SELECT SUSER_SNAME(), CONNECTIONPROPERTY('client_net_address')"
        ).fetchone()
        assert identity is not None
        account = str(identity[0])
        address = cast(str | None, identity[1])
        with audit.run_context(address):
            for source in sources:
                batch_id = _ensure_batch(conn, source)
                rows = _read_rows(input_dir / source.file_name, source.source_name)
                count = _merge_rows(conn, source.source_name, batch_id, rows)
                audit.write_audit(
                    conn,
                    account=account,
                    action="etl.load",
                    detail=f"batch {batch_id} {source.source_name}: {count} rows",
                )
                conn.commit()
                landed[source.source_name] = count
    return landed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Land synthetic batches into raw (no PHI).")
    parser.add_argument("--input", type=Path, default=Path("data/synthetic"))
    parser.add_argument("--database", default=WAREHOUSE_DATABASE)
    args = parser.parse_args(argv)
    landed = load(Path(args.input), database=str(args.database))
    print(f"landed {sum(landed.values())} rows across {len(landed)} tables into {args.database}")
    for table, count in landed.items():
        print(f"  {table}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
