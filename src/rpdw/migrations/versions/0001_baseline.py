"""Baseline: medallion schemas plus landing and audit tables.

Revision ID: 0001_baseline
Revises: None
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mssql import DATETIME2

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

# Schema names are module constants, never user input, so interpolating them into
# the DDL guard cannot carry injection.
SCHEMAS = ("raw", "staging", "core", "audit")


def upgrade() -> None:
    for schema in SCHEMAS:
        op.execute(sa.text(f"IF SCHEMA_ID('{schema}') IS NULL EXEC('CREATE SCHEMA [{schema}]')"))
    op.create_table(
        "landing_batch",
        sa.Column("batch_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
        sa.Column("source_name", sa.Unicode(200), nullable=False),
        sa.Column("content_sha256", sa.CHAR(64), nullable=False),
        sa.Column("row_count", sa.Integer, nullable=False),
        sa.Column(
            "loaded_at_utc",
            DATETIME2,
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.UniqueConstraint("content_sha256", name="uq_landing_batch_sha256"),
        schema="raw",
    )
    op.create_table(
        "event",
        sa.Column("event_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
        sa.Column(
            "occurred_at_utc",
            DATETIME2,
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.Column("account", sa.Unicode(128), nullable=False),
        sa.Column("action", sa.Unicode(128), nullable=False),
        sa.Column("client_address", sa.Unicode(64), nullable=True),
        sa.Column("detail", sa.Unicode(1000), nullable=True),
        schema="audit",
    )


def downgrade() -> None:
    op.drop_table("event", schema="audit")
    op.drop_table("landing_batch", schema="raw")
    for schema in reversed(SCHEMAS):
        op.execute(sa.text(f"IF SCHEMA_ID('{schema}') IS NOT NULL EXEC('DROP SCHEMA [{schema}]')"))
