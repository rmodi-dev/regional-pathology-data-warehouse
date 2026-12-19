"""Quarantine: one row per (rule, source row). Nothing is ever dropped.

Revision ID: 0004_quarantine
Revises: 0003_source_row_ordinal

Alembic owns this table (D7). The DQA layer writes the failing source rows here
with their payload, so a quarantined record is always explainable and recoverable.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_quarantine"
down_revision = "0003_source_row_ordinal"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quarantine",
        sa.Column("quarantine_id", sa.BigInteger, sa.Identity(always=False), primary_key=True),
        sa.Column("rule_name", sa.Unicode(80), nullable=False),
        sa.Column("dama_dimension", sa.Unicode(20), nullable=False),
        sa.Column("severity", sa.Unicode(10), nullable=False),
        sa.Column("source_relation", sa.Unicode(40), nullable=False),
        sa.Column("source_row_id", sa.BigInteger, nullable=False),
        sa.Column("batch_id", sa.BigInteger, nullable=False),
        sa.Column("specimen_id", sa.Unicode(40), nullable=False),
        sa.Column("test_code", sa.Unicode(40), nullable=True),
        sa.Column("payload", sa.UnicodeText, nullable=False),
        sa.Column(
            "detected_at_utc",
            sa.DateTime,
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.UniqueConstraint(
            "rule_name", "source_relation", "source_row_id", name="uq_quarantine_rule_row"
        ),
        schema="audit",
    )


def downgrade() -> None:
    op.drop_table("quarantine", schema="audit")
