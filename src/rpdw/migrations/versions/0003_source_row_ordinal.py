"""Deterministic landing key for raw payload tables.

Revision ID: 0003_source_row_ordinal
Revises: 0002_raw_payload

Raw lands what arrived, including duplicate business keys, which 0002 already
anticipated by giving every row a raw_row_id total order. The landing key is
(batch_id, source_row_ordinal): the ordinal is the row's 1-based position in its
source file, so re-landing identical content matches exactly one target row per
source row. Staging still deduplicates on the business key (D53).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_source_row_ordinal"
down_revision = "0002_raw_payload"
branch_labels = None
depends_on = None

# Each revision records the contract as it stood; the payload columns are unchanged
# from 0002 and are restated here so this revision stays a self-contained record.
RAW_TABLES: dict[str, tuple[str, ...]] = {
    "region": ("region_code", "region_name"),
    "site": ("site_code", "site_name", "region_code", "valid_from_utc"),
    "specimen_type": ("specimen_type_code", "specimen_type_name"),
    "test": ("test_code", "test_name", "unit"),
    "test_panel": ("panel_code", "panel_name", "valid_from_utc"),
    "panel_member": ("panel_code", "panel_valid_from_utc", "test_code"),
    "specimen": (
        "specimen_id",
        "site_code",
        "panel_code",
        "specimen_type_code",
        "received_at_utc",
    ),
    "result": (
        "specimen_id",
        "test_code",
        "resulted_at_utc",
        "authorised_at_utc",
        "reported_at_utc",
    ),
}


def upgrade() -> None:
    for table in RAW_TABLES:
        op.add_column(
            table,
            sa.Column("source_row_ordinal", sa.Integer(), nullable=True),
            schema="raw",
        )
        # Rows were inserted in file order, so raw_row_id recovers the true ordinal
        # within each batch for data landed before this revision.
        op.execute(
            f"WITH ranked AS ("
            f"SELECT source_row_ordinal, "
            f"ROW_NUMBER() OVER (PARTITION BY batch_id ORDER BY raw_row_id) AS rn "
            f"FROM raw.{table}) "
            f"UPDATE ranked SET source_row_ordinal = rn"
        )
        op.alter_column(
            table,
            "source_row_ordinal",
            existing_type=sa.Integer(),
            nullable=False,
            schema="raw",
        )
        op.create_unique_constraint(
            f"uq_{table}_batch_row",
            table,
            ["batch_id", "source_row_ordinal"],
            schema="raw",
        )


def downgrade() -> None:
    for table in reversed(RAW_TABLES):
        op.drop_constraint(f"uq_{table}_batch_row", table, schema="raw", type_="unique")
        op.drop_column(table, "source_row_ordinal", schema="raw")
