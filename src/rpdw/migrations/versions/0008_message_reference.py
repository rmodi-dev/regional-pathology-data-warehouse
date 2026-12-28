"""The observation each interface message carried, and channel reconnect events.

Revision ID: 0008_message_reference
Revises: 0007_interface_message

A result upload names the specimen and test it carried; an order names the specimen
and leaves the test empty; a reconnect names neither. The reference is what makes a
result joinable to the upload that delivered it, which is the prerequisite for the
missing-upload control (D104, D108). RAW_TABLES is restated in full so this revision
is a self-contained record, as 0003, 0005, 0006 and 0007 did.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_message_reference"
down_revision = "0007_interface_message"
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
        "specimen_id",
        "test_code",
        "sent_at_utc",
        "ack_code",
        "ack_at_utc",
    ),
}
REFERENCE_COLUMNS = ("specimen_id", "test_code")


def upgrade() -> None:
    for name in REFERENCE_COLUMNS:
        op.add_column(
            "interface_message",
            sa.Column(name, sa.Unicode(200), nullable=True),
            schema="raw",
        )


def downgrade() -> None:
    for name in reversed(REFERENCE_COLUMNS):
        op.drop_column("interface_message", name, schema="raw")
