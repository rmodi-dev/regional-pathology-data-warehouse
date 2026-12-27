"""Contract checks for the core star schema mappings: inventory, grain, keys, SCD.

SQLAlchemy declares the declarative ``__table__`` attribute as ``FromClause``.
That single boundary is cast to ``Table`` once; every other collection here is
already concretely typed, so no further casts are added.
"""

from __future__ import annotations

from typing import Any, cast

import sqlalchemy as sa

from rpdw.models import (
    Base,
    BridgePanelTest,
    DimDataDictionary,
    DimDate,
    DimSite,
    DimSiteRole,
    DimSlaTarget,
    DimSpecimenType,
    DimTest,
    DimTestPanel,
    FactAuditEvent,
    FactDqaException,
    FactInterfaceMessage,
    FactReferral,
    FactRefresh,
    FactResult,
)

EXPECTED_RELATIONS = {
    "dim_region",
    "dim_site",
    "dim_specimen_type",
    "dim_test",
    "dim_test_panel",
    "bridge_panel_test",
    "dim_date",
    "fact_result",
    "fact_dqa_exception",
    "fact_refresh",
    "fact_audit_event",
    "dim_data_dictionary",
    "dim_sla_target",
    "fact_referral",
    "dim_site_role",
    "fact_interface_message",
}
SCD2_COLUMNS = {"valid_from", "valid_to", "is_current"}


def _tables() -> list[sa.Table]:
    return list(Base.metadata.tables.values())


def _table(model: type[Base]) -> sa.Table:
    return cast(sa.Table, model.__table__)


def _columns(model: type[Base]) -> set[str]:
    return {column.name for column in _table(model).columns}


def _primary_key(model: type[Base]) -> set[str]:
    return {column.name for column in _table(model).primary_key}


def _unique_grains(model: type[Base]) -> list[set[str]]:
    grains: list[set[str]] = []
    for constraint in _table(model).constraints:
        if isinstance(constraint, sa.UniqueConstraint):
            grains.append({column.name for column in constraint.columns})
    return grains


def test_relation_inventory_is_exact() -> None:
    assert {table.name for table in _tables()} == EXPECTED_RELATIONS


def test_every_relation_lives_in_the_core_schema() -> None:
    # dbt owns core; Alembic owns raw/audit. No mapping may claim another schema.
    assert {table.schema for table in _tables()} == {"core"}


def test_scd2_dimensions_carry_validity_columns() -> None:
    for model in (DimSite, DimTestPanel):
        assert SCD2_COLUMNS <= _columns(model)
    for model in (DimSpecimenType, DimTest, DimDate):
        assert not (SCD2_COLUMNS & _columns(model))


def test_fact_grain_is_declared_unique() -> None:
    assert {"specimen_id", "test_code"} in _unique_grains(FactResult)


def test_bridge_has_composite_primary_key() -> None:
    assert _primary_key(BridgePanelTest) == {"panel_sk", "test_sk"}


def test_exception_fact_is_keyed_on_rule_and_source_row() -> None:
    assert _primary_key(FactDqaException) == {"rule_name", "source_relation", "source_row_id"}


def test_exception_fact_carries_conformed_dimension_keys() -> None:
    table = _table(FactDqaException)
    site = table.columns["site_sk"]
    date = table.columns["date_sk"]
    assert isinstance(site.type, sa.CHAR)
    assert site.nullable is True
    assert any(fk.target_fullname == "core.dim_site.site_sk" for fk in site.foreign_keys)
    assert isinstance(date.type, sa.Integer)
    assert date.nullable is False
    assert any(fk.target_fullname == "core.dim_date.date_sk" for fk in date.foreign_keys)


def test_refresh_fact_is_keyed_on_batch_and_carries_the_load_date() -> None:
    assert _primary_key(FactRefresh) == {"batch_id"}
    table = _table(FactRefresh)
    load_date = table.columns["load_date_sk"]
    assert isinstance(load_date.type, sa.Integer)
    assert load_date.nullable is False
    assert any(fk.target_fullname == "core.dim_date.date_sk" for fk in load_date.foreign_keys)


def test_audit_event_fact_is_keyed_on_event_and_keeps_the_address_nullable() -> None:
    assert _primary_key(FactAuditEvent) == {"event_id"}
    table = _table(FactAuditEvent)
    event_date = table.columns["event_date_sk"]
    assert isinstance(event_date.type, sa.Integer)
    assert event_date.nullable is False
    assert any(fk.target_fullname == "core.dim_date.date_sk" for fk in event_date.foreign_keys)
    # D9's null-for-non-run contract must survive the projection into core.
    assert table.columns["client_address"].nullable is True
    assert table.columns["detail"].nullable is True


def test_data_dictionary_is_keyed_on_relation_and_column() -> None:
    assert _primary_key(DimDataDictionary) == {"relation_name", "column_name"}


def test_sla_target_is_keyed_on_panel_and_interval() -> None:
    assert _primary_key(DimSlaTarget) == {"panel_code", "interval_name"}
    table = _table(DimSlaTarget)
    assert isinstance(table.columns["target_minutes"].type, sa.Integer)
    assert table.columns["target_minutes"].nullable is False


def test_referral_fact_is_keyed_on_referral_and_resolves_two_sites() -> None:
    assert _primary_key(FactReferral) == {"referral_id"}
    table = _table(FactReferral)
    referring = table.columns["referring_site_sk"]
    performing = table.columns["performing_site_sk"]
    # Dispatch can precede the first site version; receipt never does for a hub.
    assert referring.nullable is True
    assert performing.nullable is False
    for column in (referring, performing):
        assert isinstance(column.type, sa.CHAR)
        assert any(fk.target_fullname == "core.dim_site.site_sk" for fk in column.foreign_keys)
    transport = table.columns["transport_minutes"]
    assert isinstance(transport.type, sa.Integer)
    assert transport.nullable is True


def test_site_role_is_keyed_on_site_code() -> None:
    assert _primary_key(DimSiteRole) == {"site_code"}
    table = _table(DimSiteRole)
    assert isinstance(table.columns["site_role"].type, sa.Unicode)
    assert table.columns["site_role"].nullable is False


def test_interface_message_keeps_the_native_token_and_the_derived_outcome() -> None:
    assert _primary_key(FactInterfaceMessage) == {"message_id"}
    table = _table(FactInterfaceMessage)
    assert table.columns["ack_outcome"].nullable is False
    # The native token and the derived timing are absent exactly when unanswered.
    assert table.columns["ack_code"].nullable is True
    assert table.columns["ack_at_utc"].nullable is True
    assert table.columns["ack_seconds"].nullable is True
    # A message sent before the first site version keeps its row with a NULL key.
    assert table.columns["site_sk"].nullable is True


def test_fact_intervals_are_nullable_integer_minutes() -> None:
    intervals = {
        "receipt_to_result_minutes",
        "receipt_to_authorise_minutes",
        "result_to_report_minutes",
    }
    assert intervals <= _columns(FactResult)
    table = _table(FactResult)
    for name in intervals:
        column = table.columns[name]
        assert isinstance(column.type, sa.Integer)
        assert column.nullable is True


def test_fact_targets_are_required_and_breaches_follow_their_interval() -> None:
    table = _table(FactResult)
    stems = ("receipt_to_result", "receipt_to_authorise", "result_to_report")
    for stem in stems:
        target = table.columns[f"{stem}_target_minutes"]
        assert isinstance(target.type, sa.Integer)
        assert target.nullable is False
        breach = table.columns[f"{stem}_breach"]
        assert isinstance(breach.type, sa.Integer)
        assert breach.nullable is True


def _is_date_spine_key(table: sa.Table, column: sa.Column[Any]) -> bool:
    if table.name == "dim_date" and column.name == "date_sk":
        return True

    return any(fk.target_fullname == "core.dim_date.date_sk" for fk in column.foreign_keys)


def test_surrogate_keys_are_sha256_hex_except_the_date_spine() -> None:
    for table in _tables():
        for column in table.columns:
            if not column.name.endswith("_sk"):
                continue

            if _is_date_spine_key(table, column):
                assert isinstance(column.type, sa.Integer)
                continue

            assert isinstance(column.type, sa.CHAR)
            assert column.type.length == 64
