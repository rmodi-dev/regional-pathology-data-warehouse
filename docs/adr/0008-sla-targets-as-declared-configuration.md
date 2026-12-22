# ADR 0008 — Turnaround targets as declared configuration, not landed payload

Status: Accepted
Date: 2026-12-22

## Context

The TAT and SLA page needs a per-panel target for each of the three turnaround intervals, so attainment and breach can be measured rather than asserted. Two mechanisms were available. Landing a `raw.sla_target` table would make the targets look like any other arrived payload: a new Alembic revision, a widened `RAW_TABLES` contract, a new emitted CSV and manifest entry, an ETL natural key, a staging view and then the core dimension. Declaring the targets in `rpdw.sla` and generating the core dimension from them reuses the mechanism already chosen for the data dictionary (D88).

The provenance differs, and that is the deciding fact. Specimen and result rows are observations that arrived from sites; the batch manifest hashes them and the audit trail attributes the load. Turnaround targets are none of those things. They are policy this project declares. There is no instrument, LIS or service-agreement feed behind them, and landing them through `raw` would imply one.

## Decision

`src/rpdw/sla.py` declares the targets as a typed tuple of `(panel_code, interval_name, target_minutes)`. `scripts/emit_sla_targets.py` owns both artifacts it writes — `dbt/models/core/dim_sla_target.sql` and `dbt/models/core/sla_target_unit_test.yml` — and nothing else edits them. The targets are illustrative synthetic configuration, chosen to straddle the synthetic workload's distribution so the report shows both attainment and breach; they are not a service agreement with any organisation and are never presented as one.

Three contracts hold the chain. The committed artifacts must equal the generator's rendering, so a hand-edit fails. The generator's rows must equal the declared policy, so an unregenerated policy change fails. And the row set must cover exactly the panels declared in `rpdw.synth.PANEL_VERSIONS` crossed with the interval columns on `core.fact_result`, so a new panel or interval without a target fails rather than going unmeasured.

Targets are keyed on panel code, not on the SCD2 panel version: a target is a property of the panel entity, not of a composition revision. The breach comparison is therefore computed in T-SQL through the panel dimension and persisted on the fact, so the semantic model never needs a join that would fan across panel versions.

## Consequences

No migration, no change to the raw contract, the ETL, staging, the batch manifest or the percentile baseline. The policy is reviewed as code and its consequences are testable in CI. A future feed of real targets would arrive as landed payload and supersede this ADR; until then, declaring them is the truthful model of where they come from. The generated dimension is small enough that a full row-set unit fixture is honest rather than fabricated, which is the same reason the dictionary generator owns its fixture.
