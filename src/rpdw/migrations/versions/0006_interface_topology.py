"""Interface topology: instruments and the channels that connect them to the LIS.

Revision ID: 0006_interface_topology
Revises: 0005_referral

Instruments and channels are reference data about the interface estate, so they land
as payload alongside the observations they carry. The message log follows in its own
revision. RAW_TABLES is restated in full so this revision is a self-contained record
of the contract as it stands, the same way 0003 and 0005 did (D101).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_interface_topology"
down_revision = "0005_referral"
branch_labels = None
depends_on = None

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
}
NEW_TABLES = ("instrument", "interface_channel")


def upgrade() -> None:
    for table in NEW_TABLES:
        op.create_table(
            table,
            sa.Column("raw_row_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
            *[sa.Column(name, sa.Unicode(200), nullable=True) for name in RAW_TABLES[table]],
            sa.Column("source_row_ordinal", sa.Integer(), nullable=False),
            sa.Column("batch_id", sa.BigInteger, nullable=False),
            sa.UniqueConstraint("batch_id", "source_row_ordinal", name=f"uq_{table}_batch_row"),
            schema="raw",
        )


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table, schema="raw")
