"""Referral observations: spoke-to-hub transport of a specimen.

Revision ID: 0005_referral
Revises: 0004_quarantine

A referral is an event that happened, so it lands as payload rather than being
declared as policy (contrast ADR 0008). The payload columns are restated here in
full so this revision is a self-contained record of the contract as it stands,
the same way 0003 restated 0002. Transport minutes are deliberately absent: they
are derived from the two timestamps downstream, never landed (D95).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_referral"
down_revision = "0004_quarantine"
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
}


def upgrade() -> None:
    op.create_table(
        "referral",
        sa.Column("raw_row_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
        *[sa.Column(name, sa.Unicode(200), nullable=True) for name in RAW_TABLES["referral"]],
        sa.Column("source_row_ordinal", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("batch_id", "source_row_ordinal", name="uq_referral_batch_row"),
        schema="raw",
    )


def downgrade() -> None:
    op.drop_table("referral", schema="raw")
