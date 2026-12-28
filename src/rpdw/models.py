"""Read mappings over the dbt-owned core star schema. All data is synthetic.

These classes describe join paths and column types for typed reads. They never
create or alter anything: dbt owns every relation here (D7, D36), and Alembic's
target_metadata stays None so autogenerate cannot claim a dbt-owned object.
"""

from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.mssql import DATETIME2
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

CORE_SCHEMA = "core"
SK = sa.CHAR(64)


class Base(DeclarativeBase):
    """Declarative base for the read mappings; never used to emit DDL."""


class DimRegion(Base):
    """Single geographic label; SCD1 corrections overwrite."""

    __tablename__ = "dim_region"
    __table_args__ = {"schema": CORE_SCHEMA}

    region_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    region_code: Mapped[str] = mapped_column(sa.Unicode(20), unique=True)
    region_name: Mapped[str] = mapped_column(sa.Unicode(80))


class DimSite(Base):
    """SCD2: historical results keep the site attributes true at receipt."""

    __tablename__ = "dim_site"
    __table_args__ = {"schema": CORE_SCHEMA}

    site_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    site_code: Mapped[str] = mapped_column(sa.Unicode(20))
    site_name: Mapped[str] = mapped_column(sa.Unicode(120))
    region_sk: Mapped[str] = mapped_column(SK, sa.ForeignKey("core.dim_region.region_sk"))
    valid_from: Mapped[datetime] = mapped_column(DATETIME2)
    valid_to: Mapped[datetime | None] = mapped_column(DATETIME2)
    is_current: Mapped[bool] = mapped_column(sa.Boolean)


class DimSpecimenType(Base):
    """Controlled vocabulary; SCD1."""

    __tablename__ = "dim_specimen_type"
    __table_args__ = {"schema": CORE_SCHEMA}

    specimen_type_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    specimen_type_code: Mapped[str] = mapped_column(sa.Unicode(20), unique=True)
    specimen_type_name: Mapped[str] = mapped_column(sa.Unicode(80))


class DimTest(Base):
    """Analyte identity; SCD1."""

    __tablename__ = "dim_test"
    __table_args__ = {"schema": CORE_SCHEMA}

    test_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    test_code: Mapped[str] = mapped_column(sa.Unicode(20), unique=True)
    test_name: Mapped[str] = mapped_column(sa.Unicode(120))
    unit: Mapped[str] = mapped_column(sa.Unicode(20))


class DimTestPanel(Base):
    """SCD2: historical ordering context survives panel changes."""

    __tablename__ = "dim_test_panel"
    __table_args__ = {"schema": CORE_SCHEMA}

    panel_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    panel_code: Mapped[str] = mapped_column(sa.Unicode(20))
    panel_name: Mapped[str] = mapped_column(sa.Unicode(120))
    valid_from: Mapped[datetime] = mapped_column(DATETIME2)
    valid_to: Mapped[datetime | None] = mapped_column(DATETIME2)
    is_current: Mapped[bool] = mapped_column(sa.Boolean)


class BridgePanelTest(Base):
    """Resolves panel/analyte many-to-many so fact aggregation never fans out."""

    __tablename__ = "bridge_panel_test"
    __table_args__ = {"schema": CORE_SCHEMA}

    panel_sk: Mapped[str] = mapped_column(
        SK, sa.ForeignKey("core.dim_test_panel.panel_sk"), primary_key=True
    )
    test_sk: Mapped[str] = mapped_column(
        SK, sa.ForeignKey("core.dim_test.test_sk"), primary_key=True
    )


class DimDate(Base):
    """Generated calendar spine; integer yyyymmdd key sorts and reads naturally."""

    __tablename__ = "dim_date"
    __table_args__ = {"schema": CORE_SCHEMA}

    date_sk: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    calendar_date: Mapped[date] = mapped_column(sa.Date, unique=True)
    calendar_year: Mapped[int] = mapped_column(sa.SmallInteger)
    calendar_month: Mapped[int] = mapped_column(sa.SmallInteger)
    calendar_day: Mapped[int] = mapped_column(sa.SmallInteger)
    iso_weekday: Mapped[int] = mapped_column(sa.SmallInteger)
    month_name: Mapped[str] = mapped_column(sa.Unicode(20))


class FactResult(Base):
    """One row per specimen-test result line; timestamps are UTC, durations derived."""

    __tablename__ = "fact_result"
    __table_args__ = (
        sa.UniqueConstraint("specimen_id", "test_code", name="uq_fact_result_grain"),
        {"schema": CORE_SCHEMA},
    )

    result_sk: Mapped[str] = mapped_column(SK, primary_key=True)
    specimen_id: Mapped[str] = mapped_column(sa.Unicode(40))
    test_code: Mapped[str] = mapped_column(sa.Unicode(20))
    site_sk: Mapped[str] = mapped_column(SK, sa.ForeignKey("core.dim_site.site_sk"))
    panel_sk: Mapped[str] = mapped_column(SK, sa.ForeignKey("core.dim_test_panel.panel_sk"))
    test_sk: Mapped[str] = mapped_column(SK, sa.ForeignKey("core.dim_test.test_sk"))
    specimen_type_sk: Mapped[str] = mapped_column(
        SK, sa.ForeignKey("core.dim_specimen_type.specimen_type_sk")
    )
    received_date_sk: Mapped[int] = mapped_column(
        sa.Integer, sa.ForeignKey("core.dim_date.date_sk")
    )
    batch_id: Mapped[int] = mapped_column(sa.BigInteger)
    received_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    resulted_at_utc: Mapped[datetime | None] = mapped_column(DATETIME2)
    authorised_at_utc: Mapped[datetime | None] = mapped_column(DATETIME2)
    reported_at_utc: Mapped[datetime | None] = mapped_column(DATETIME2)
    receipt_to_result_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    receipt_to_authorise_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    result_to_report_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    receipt_to_result_target_minutes: Mapped[int] = mapped_column(sa.Integer)
    receipt_to_authorise_target_minutes: Mapped[int] = mapped_column(sa.Integer)
    result_to_report_target_minutes: Mapped[int] = mapped_column(sa.Integer)
    receipt_to_result_breach: Mapped[int | None] = mapped_column(sa.Integer)
    receipt_to_authorise_breach: Mapped[int | None] = mapped_column(sa.Integer)
    result_to_report_breach: Mapped[int | None] = mapped_column(sa.Integer)


class FactDqaException(Base):
    """One row per quarantined source row; first detection survives quarantine refresh."""

    __tablename__ = "fact_dqa_exception"
    __table_args__ = {"schema": CORE_SCHEMA}

    rule_name: Mapped[str] = mapped_column(sa.Unicode(80), primary_key=True)
    source_relation: Mapped[str] = mapped_column(sa.Unicode(40), primary_key=True)
    source_row_id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True)
    dama_dimension: Mapped[str] = mapped_column(sa.Unicode(20))
    severity: Mapped[str] = mapped_column(sa.Unicode(10))
    batch_id: Mapped[int] = mapped_column(sa.BigInteger)
    specimen_id: Mapped[str] = mapped_column(sa.Unicode(40))
    test_code: Mapped[str | None] = mapped_column(sa.Unicode(40))
    site_sk: Mapped[str | None] = mapped_column(SK, sa.ForeignKey("core.dim_site.site_sk"))
    date_sk: Mapped[int] = mapped_column(sa.Integer, sa.ForeignKey("core.dim_date.date_sk"))
    payload: Mapped[str] = mapped_column(sa.UnicodeText)
    detected_at_utc: Mapped[datetime] = mapped_column(sa.DateTime)


class FactRefresh(Base):
    """One row per landed batch: the refresh trail behind every core row."""

    __tablename__ = "fact_refresh"
    __table_args__ = {"schema": CORE_SCHEMA}

    batch_id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True)
    source_name: Mapped[str] = mapped_column(sa.Unicode(200))
    content_sha256: Mapped[str] = mapped_column(sa.CHAR(64))
    row_count: Mapped[int] = mapped_column(sa.Integer)
    loaded_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    load_date_sk: Mapped[int] = mapped_column(sa.Integer, sa.ForeignKey("core.dim_date.date_sk"))


class FactAuditEvent(Base):
    """One row per audit event; append-only, so it grows as the pipeline runs."""

    __tablename__ = "fact_audit_event"
    __table_args__ = {"schema": CORE_SCHEMA}

    event_id: Mapped[int] = mapped_column(sa.BigInteger, primary_key=True)
    occurred_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    account: Mapped[str] = mapped_column(sa.Unicode(128))
    action: Mapped[str] = mapped_column(sa.Unicode(128))
    client_address: Mapped[str | None] = mapped_column(sa.Unicode(64))
    detail: Mapped[str | None] = mapped_column(sa.Unicode(1000))
    event_date_sk: Mapped[int] = mapped_column(sa.Integer, sa.ForeignKey("core.dim_date.date_sk"))


class DimDataDictionary(Base):
    """Derived column dictionary for the core star; generated from these mappings."""

    __tablename__ = "dim_data_dictionary"
    __table_args__ = {"schema": CORE_SCHEMA}

    relation_name: Mapped[str] = mapped_column(sa.Unicode(128), primary_key=True)
    column_name: Mapped[str] = mapped_column(sa.Unicode(128), primary_key=True)
    relation_purpose: Mapped[str] = mapped_column(sa.Unicode(400))
    ordinal_position: Mapped[int] = mapped_column(sa.Integer)
    data_type: Mapped[str] = mapped_column(sa.Unicode(64))
    is_nullable: Mapped[bool] = mapped_column(sa.Boolean)


class FactReferral(Base):
    """One row per spoke-to-hub referral; transport minutes derived from the timestamps."""

    __tablename__ = "fact_referral"
    __table_args__ = {"schema": CORE_SCHEMA}

    referral_id: Mapped[str] = mapped_column(sa.Unicode(20), primary_key=True)
    specimen_id: Mapped[str] = mapped_column(sa.Unicode(40))
    referring_site_sk: Mapped[str | None] = mapped_column(
        SK, sa.ForeignKey("core.dim_site.site_sk")
    )
    performing_site_sk: Mapped[str] = mapped_column(SK, sa.ForeignKey("core.dim_site.site_sk"))
    dispatched_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    received_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    transport_minutes: Mapped[int | None] = mapped_column(sa.Integer)
    received_date_sk: Mapped[int] = mapped_column(
        sa.Integer, sa.ForeignKey("core.dim_date.date_sk")
    )
    batch_id: Mapped[int] = mapped_column(sa.BigInteger)


class DimSiteRole(Base):
    """Declared hub/spoke role per site entity; generated from the routing policy."""

    __tablename__ = "dim_site_role"
    __table_args__ = {"schema": CORE_SCHEMA}

    site_code: Mapped[str] = mapped_column(sa.Unicode(20), primary_key=True)
    site_role: Mapped[str] = mapped_column(sa.Unicode(10))


class FactInterfaceMessage(Base):
    """One row per interface message; degenerate dimensions and a normalised outcome."""

    __tablename__ = "fact_interface_message"
    __table_args__ = {"schema": CORE_SCHEMA}

    message_id: Mapped[str] = mapped_column(sa.Unicode(20), primary_key=True)
    channel_code: Mapped[str] = mapped_column(sa.Unicode(20))
    instrument_code: Mapped[str] = mapped_column(sa.Unicode(20))
    site_code: Mapped[str] = mapped_column(sa.Unicode(20))
    site_sk: Mapped[str | None] = mapped_column(SK, sa.ForeignKey("core.dim_site.site_sk"))
    protocol: Mapped[str] = mapped_column(sa.Unicode(10))
    direction: Mapped[str] = mapped_column(sa.Unicode(20))
    message_type: Mapped[str] = mapped_column(sa.Unicode(20))
    ack_code: Mapped[str | None] = mapped_column(sa.Unicode(10))
    ack_outcome: Mapped[str] = mapped_column(sa.Unicode(10))
    sent_at_utc: Mapped[datetime] = mapped_column(DATETIME2)
    ack_at_utc: Mapped[datetime | None] = mapped_column(DATETIME2)
    ack_seconds: Mapped[int | None] = mapped_column(sa.Integer)
    sent_date_sk: Mapped[int] = mapped_column(sa.Integer, sa.ForeignKey("core.dim_date.date_sk"))
    batch_id: Mapped[int] = mapped_column(sa.BigInteger)
    specimen_id: Mapped[str | None] = mapped_column(sa.Unicode(40))
    test_code: Mapped[str | None] = mapped_column(sa.Unicode(20))


class DimSlaTarget(Base):
    """Declared synthetic turnaround target per panel and interval; generated."""

    __tablename__ = "dim_sla_target"
    __table_args__ = {"schema": CORE_SCHEMA}

    panel_code: Mapped[str] = mapped_column(sa.Unicode(20), primary_key=True)
    interval_name: Mapped[str] = mapped_column(sa.Unicode(40), primary_key=True)
    target_minutes: Mapped[int] = mapped_column(sa.Integer)
