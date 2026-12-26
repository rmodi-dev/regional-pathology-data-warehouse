"""Interface message log: what each channel carried and how it was acknowledged.

Revision ID: 0007_interface_message
Revises: 0006_interface_topology

The acknowledgement lands as the protocol's own token (HL7 AA/AE/AR, ASTM ACK/NAK,
empty for no response); normalising it into an outcome is a core concern, not a
landing one. RAW_TABLES is restated in full so this revision is a self-contained
record of the contract as it stands, as 0003, 0005 and 0006 did (D102).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_interface_message"
down_revision = "0006_interface_topology"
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
    "interface_message": (
        "message_id",
        "channel_code",
        "message_type",
        "sent_at_utc",
        "ack_code",
        "ack_at_utc",
    ),
}
NEW_TABLES = ("interface_message",)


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
