"""Raw payload landing tables: as-landed strings plus batch attribution.

Revision ID: 0002_raw_payload
Revises: 0001_baseline

Payload columns land as nullable NVARCHAR(200) strings; staging types and
deduplicates them, and DQA (stage 7) owns defect routing. raw_row_id gives the
landing layer a total order so staging deduplication is deterministic even for
duplicate rows inside one batch. batch_id is warehouse-assigned at load time and
links every row to raw.landing_batch. Alembic owns these tables (D7, D41).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_raw_payload"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None

# Single source of truth for the raw payload contract: table -> payload columns.
# The dbt sources, the staging inventory and the contract tests derive from it.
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
    for table, columns in RAW_TABLES.items():
        op.create_table(
            table,
            sa.Column("raw_row_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
            *[sa.Column(name, sa.Unicode(200), nullable=True) for name in columns],
            sa.Column("batch_id", sa.BigInteger, nullable=False),
            schema="raw",
        )


def downgrade() -> None:
    for table in reversed(RAW_TABLES):
        op.drop_table(table, schema="raw")
