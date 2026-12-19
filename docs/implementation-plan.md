# Implementation Plan

This plan governs delivery: one concern per commit, small coupled commits with explicit gates, and no stage opening while CI is red. A stage closes only when every predicted gate has been met with observed output and any bring-up, drill, deployment or demo transcript is committed to `docs/evidence/`. Evidence-recording commits follow the behaviour commit within the same stage; the initial scaffold is a single commit.

## Stage table

| Stage | Scope | Gate highlights |
| --- | --- | --- |
| 0 | Repo scaffold and hygiene: gitignore, pyproject + uv.lock, Makefile, Compose skeleton, README, plan, ADRs 0001–0006, requirements/architecture/test-strategy skeletons, infra README, pre-commit, dormant CI | Pre-commit green; CI run number observed; uv.lock committed; clean git status. VM gate N/A (no VM yet) |
| 1 | VM provisioning: shared cloud-init bootstrap; Hyper-V build-seed and provision scripts (defaulting to Recommended specs, D8); Terraform Azure-primary/AWS-secondary feeding the same user-data | Bring-up transcript; fail-fast validation demonstrated; terraform validate + plan transcripts (apply is demo-only, D6) |
| 2 | SQL Server Express container and connection: explicit Express PID, prompted SA password, loopback bind, verified healthcheck; CI ephemeral SQL Server as a step with runtime-generated masked password; integration job activated | @@VERSION and edition transcript; pyodbc smoke; SSH-forward proof from Windows; CI green with integration live |
| 3 | Alembic baseline: schemas raw/staging/core/audit plus landing and audit tables (DDL boundary per D7) | upgrade → downgrade → upgrade round-trip on real SQL Server; head derived via ScriptDirectory |
| 4 | Star-schema models and dbt project: grain, SCD2 on site and test-panel dimensions, panel-membership bridge, region as the single geographic dimension | dbt parse/compile/build green; dbt unit tests with inline fixtures; schema tests declared |
| 5 | Synthetic generator: at least three sites, seeded determinism, injected defect classes with a committed expected-defects manifest | Same-seed byte-identical hash test; manifest committed; volume within the 10 GB cap |
| 6 | ETL landing raw → staging → core: batch manifest, idempotent MERGE on natural keys, dbt incrementals | Double-run zero-delta transcript (counts and checksums); deltas predicted then reconciled |
| 7 | DQA rules and quarantine: GX suites, DAMA-tagged rules with severities, quarantine-not-drop routing, reprocess path | Quarantine counts equal the generator manifest; clean-path counts reconcile; re-run idempotent |
| 8 | Turnaround and exception facts: three interval measures, negatives routed to DQA never clamped, fact_dqa_exception, SQL percentile evidence | Known-truth assertions from the seed; SQL median/p90 artifacts committed as the DAX contract baseline |
| 9 | Power BI .pbip: Import-mode semantic model, DAX measure contracts, Overview / Site Comparison / Specimen-Panel drillthrough / DQA Exceptions pages, accessibility policy | Manual Windows gate over the forward; DAX matched against stage-8 SQL evidence; screenshots |
| 10 | .pbix release artifact and screenshots: Desktop Save-As compile, SHA256 recorded, pre-release attachment (D4) | Release download verified; hash match; screenshots committed |
| 11 | Backup/restore drill: uncompressed BACKUP WITH CHECKSUM (Express has no backup compression), RESTORE VERIFYONLY, restore-to-scratch WITH MOVE, reconciliation | Drill transcript committed; restored counts and checksums match |
| 12 | Monitoring profile: always-on Prometheus + node-exporter + cAdvisor + SQL Server size gauge against the 10 GB cap; loopback binds, explicit memory limits, 7-day retention | Targets-up transcript; limits and retention visible in Compose |
| 13 | Packaging verification: wheel build, wheel-contents unit test, production-import smoke (D3), CI wheel job | Wheel test green; --no-dev --frozen smoke green |
| 14 | Evidence ledger: every artifact indexed by stage, commit SHA, observed CI run number, hash, gate outcome | Link lint green; every README claim maps to a ledger row |
| 15 | Documentation review: reviewer tone, resolving cross-references, no hard-wrapped prose, artifact-backed claims, private notes out | Doc lints green; review checklist committed |
| 16 | Release tag v1.0.0 on the reviewed tree; final .pbix attached; release notes link the ledger | Tag CI green; artifact hash verified; no force-push in history |

## Definition of done (every stage)

Tests counted and predicted before delivery as deltas against the last observed counts; observed counts recorded. Windows: ruff format/check, pyright, pytest green. VM: full suite green against real SQL Server, runtime gates exercised where applicable, container rebuilt whenever `src/` changed. CI green on the pushed commit with the run number observed, never predicted. Documentation and evidence updated in the same commit as the behaviour they describe (evidence-recording commits follow within the stage). If a gate cannot run — no VM yet, no sandbox available — that is stated explicitly, never implied.

## Interface policy

Power BI is the only GUI. Everything else is CLI and reviewer-facing documentation. Web-shaped norms from the engagement template are carried as conditional standards (D3): they activate only if a web surface enters scope. The audit context-binding norm applies ETL-shaped per D9.

## Honesty policy

All data is synthetic; every data-facing surface declares it. No benchmark, throughput, uptime or performance claim without a captured artifact. Known defects are documented with cause and fix status. No invented metrics, CI run numbers or test counts; unknown counts are stated as unknown.

## Deferred additions

Grafana (Power BI is the dashboard surface; a second one duplicates it), DirectQuery and scheduled cloud refresh (Import mode fits the synthetic volume and avoids a gateway), an on-premises data gateway, GCP and Oracle (ADR 0006), ARM, additional geographic labels beyond the single `region` dimension.

## Amendments log

| ID | Date | Decision | Status |
| --- | --- | --- | --- |
| D1 | 2026-12-14 | Image lives on MCR, not Docker Hub; MSSQL_PID=Express is explicit because the image otherwise defaults to Developer (non-production licence) | Accepted |
| D2 | 2026-12-14 | DQA framework is Great Expectations; Soda rejected: v4 is Elastic License 2.0 and its failed-row persistence is Enterprise-gated (ADR 0003) | Accepted |
| D3 | 2026-12-14 | Production-import smoke imports the ETL package; async-route and overflow-wrapper norms are conditional on a web surface entering scope | Accepted |
| D4 | 2026-12-14 | .pbix attaches to a pre-release at stage 10 and is refreshed on the final v1.0.0 release | Accepted |
| D5 | 2026-12-14 | Express has no SQL Server Agent; a host systemd timer drives scheduled ETL | Accepted |
| D6 | 2026-12-14 | terraform validate + plan are mandatory gates; apply transcripts exist only when free credits are exercised | Accepted |
| D7 | 2026-12-14 | Alembic owns schemas plus raw/audit/quarantine tables; dbt owns staging/core relations; no object has two owners | Accepted |
| D8 | 2026-12-14 | Hyper-V provisioning defaults to Recommended specs (4 vCPU, 8 GB RAM, 64 GB disk, 4 GB encrypted swap); Minimum remains the fail-fast floor | Accepted |
| D9 | 2026-12-14 | Audit client address binds per ETL run via a run-scoped context variable read by the audit writer; null-for-non-run pinned as its own test | Accepted |
| D10 | 2026-12-15 | Licence: MIT. LICENSE committed at 81287d3; holder Robert Mödi confirmed. SPDX licence metadata in pyproject deferred to stage 13 packaging verification | Accepted |
| D11 | 2026-12-15 | Repository hygiene: CI/licence/Python badges; SECURITY.md with GitHub private vulnerability reporting; About description and topics; Dependabot weekly for github-actions and uv. Branch protection deliberately not enabled — it would block the agreed direct-push-to-main delivery flow | Accepted |
| D12 | 2026-12-15 | Bootstrap renderer contract: user-data.yml carries exactly eight lowercase ${...} placeholders (timezone, operator_username, ssh_authorized_keys_json, tailscale_auth_key, swap_size_gb, min_vcpu, min_ram_gb, min_disk_gb); shell variables use bare $name so both renderers substitute only the contract set; pinned by tests/unit/test_bootstrap_contract.py | Accepted |
| D13 | 2026-12-15 | Encrypted swap via plain dm-crypt on a loop-backed swapfile with an ephemeral /dev/urandom key (aes-xts-plain64, 512-bit), re-keyed each boot by a systemd oneshot; hibernation unsupported on a VM | Accepted |
| D14 | 2026-12-15 | Hyper-V bootstrap success signalled through KVP pool 1 (guest-to-host), key rpdw_bootstrap, gated on the spec check; non-Hyper-V platforms skip the KVP write and signal via cloud-init status over the tailnet | Accepted |
| D15 | 2026-12-15 | Gate sequence revised: fixers first (tidy, ruff format, ruff check --fix), then two pre-commit passes (first may fix, second must be all-Passed), then read-only checks, status, add, commit, push, final status; post-gate tidy dropped — the second pre-commit pass is the after-gate verification | Accepted |
| D16 | 2026-12-15 | GitHub-first evidence: run conclusions, step conclusions and committed bytes are verified via the public API and byte-level reads, and assertions are executed in the sandbox; local pastes are required only for what anonymous GitHub cannot show (job-log text is 403, VM bring-up console, Power BI manual gates) | Accepted |
| D17 | 2026-12-15 | A netplan drop-in matching eth* with dhcp4 plus netplan apply lets the hot-added management NIC self-configure; renderer placeholder contract unchanged | Superseded by D21 |
| D18 | 2026-12-15 | Adopt the operator-provisioned Hyper-V seed/provision automation (key reuse/generation, LAN discovery + ARP occupancy probe, static management NIC, seed cleanup, dry-run), adapted to RPDW; replaces the leaner 1B scripts for their richer automation | Accepted |
| D19 | 2026-12-15 | Renderer contract switches to `__UPPER_TOKEN__` (12 tokens in user-data.yml plus `__VM_NAME__` for meta-data); residual guard `__[A-Z0-9_]+__`; Terraform uses literal replace(); supersedes D12 | Accepted |
| D20 | 2026-12-15 | Bootstrap confirmation via SSH marker PLATFORM BOOTSTRAP OK in /var/log/rpdw-bootstrap.log with refreshed targets (KVP IPs, tailnet IP, MagicDNS); success writes /etc/cloud/cloud-init.disabled enabling safe seed cleanup; supersedes D14 | Accepted |
| D21 | 2026-12-15 | Management NIC uses a static LAN address matched by deterministic MAC (set-name rpdwmgmt0), hot-added after bootstrap; supersedes D17 | Accepted |
| D22 | 2026-12-15 | Swap is a fixed 4 GB VHDX discovered by exact byte size, encrypted with plain dm-crypt and an ephemeral key; supersedes D13 | Accepted |
| D23 | 2026-12-15 | OS initially retained at Ubuntu 24.04 LTS per the meta-prompt VM table | Superseded by D27 |
| D24 | 2026-12-15 | Prompt defaults per operator direction: VM name = next-free algorithm, Timezone = Africa/Kampala, OperatorUsername = rpdw; overridable at prompt | Accepted |
| D25 | 2026-12-15 | Console break-glass is a SHA-512 crypt hash prompted hidden and embedded only in the seed; SSH remains key-only | Accepted |
| D26 | 2026-12-15 | Ubuntu 26.04 LTS (Resolute) per operator direction and the highest-contemporary-standards discipline, superseding the meta-prompt table's 24.04; VM pattern rpdw-u2604-aNN; Python 3.12 uv-managed because 26.04 ships 3.14 and python3.12 is absent from its repositories | Accepted |
| D27 | 2026-12-15 | Provisioning logs align to infra/logs/ and .gitignore broadens to infra/**/logs/, infra/**/seed/, infra/**/*.vhdx so script output is ignored wherever written | Accepted |
| D28 | 2026-12-17 | terraform validate is the credential-free gate for the cloud module; plan/apply require provider authentication and available credits and are deferred when none are available, keeping the $0 constraint; the provider lock file is committed and .terraform/ ignored | Accepted |
| D29 | 2026-12-18 | Stage 2 bootstraps Microsoft ODBC Driver 18 (`msodbcsql18`) and `unixodbc-dev` in the shared cloud-init so pyodbc runs on the VM, Windows host and CI; the existing stage-1 VM runs the install script once or is rebuilt (ADR 0007) | Accepted |
| D30 | 2026-12-18 | The CI integration job starts an ephemeral SQL Server container as a step, generates a masked per-run SA password, and remains gated by `SQL_INTEGRATION_ENABLED` until enabled (ADR 0007) | Accepted |
| D31 | 2026-12-18 | The SQL client defaults to the IPv4 loopback literal, not the hostname: the compose port binds IPv4 only and ODBC Driver 18 was observed to stall on `localhost`; pinned by a unit test | Accepted |
| D32 | 2026-12-18 | The CI integration job also runs on `workflow_dispatch`, so the gate can be exercised on demand without depending on repository-variable state | Accepted |
| D33 | 2026-12-18 | The warehouse lives in its own `rpdw` database, created by an idempotent pre-step (`scripts/ensure_database.py`) rather than a revision, because CREATE DATABASE cannot run inside the transaction Alembic wraps migrations in | Accepted |
| D34 | 2026-12-18 | Migrations ship inside the package at `src/rpdw/migrations/` so the wheel carries them; the runtime URL is derived from `rpdw.db.engine_url()` and never stored in `alembic.ini` | Accepted |
| D35 | 2026-12-18 | `reportMissingTypeStubs` is disabled project-wide because Alembic's inline typing is incomplete; it is a stub-availability rule, and every other strict check remains enabled | Accepted |
| D36 | 2026-12-18 | The SQLAlchemy models are read mappings over dbt-owned `core` relations and never emit DDL; Alembic's `target_metadata` stays `None` so autogenerate cannot claim a dbt-owned object | Accepted |
| D37 | 2026-12-18 | SCD2 is implemented explicitly in dbt with `valid_from`/`valid_to`/`is_current` rather than dbt snapshots, so every dimension and fact shares one deterministic SHA-256 key scheme; `dim_date` uses an integer `yyyymmdd` key | Accepted |
| D38 | 2026-12-18 | Referential integrity is asserted by dbt `relationships` tests rather than physical foreign-key constraints, because dbt's SQL Server table materialisation is CTAS-based; the ORM declares join paths only | Accepted |
| D39 | 2026-12-18 | SQLAlchemy types declarative `__table__` as `FromClause`; tests introspect through a single `cast(sa.Table, ...)` helper so strict typing sees concrete collections without weakening any rule | Accepted |
| D40 | 2026-12-18 | Reviewer-facing documents carry Mermaid diagrams — architecture, data flow, ERD, semantic model and trust boundary — so the design is legible without reading source; diagrams are reviewed with the documentation stage | Accepted |
| D41 | 2026-12-18 | Raw payload tables ship in Alembic revision 0002 within stage 4B: SQL Server validates references at CREATE VIEW time, so the dbt build gate cannot be green without them; D7 ownership unchanged and the stage-3 revision-count contract becomes a derived-head linear-graph contract | Accepted |
| D42 | 2026-12-18 | dbt project lives in dbt/; sqlserver__generate_schema_name is overridden per the adapter documentation so custom schemas are exactly staging/core; no dbt packages — built-in schema tests plus singular tests; profiles.example.yml is env-driven and profiles.yml is gitignored | Accepted |
| D43 | 2026-12-18 | as_columnstore is false for the stage-4 star: synthetic volumes are small and rowstore keeps the star legible; revisit at scale | Accepted |
| D44 | 2026-12-18 | dbt-core and dbt-sqlserver[pyodbc] are pinned >=1.12,<1.13 and move together; the adapter README pairing and PyPI stable 1.12.3 were verified 2026-12-18; uv.lock resolves the exact patches | Accepted |
| D45 | 2026-12-18 | The dbt build gate rides tests/integration on a scratch database, so the CI workflow is unchanged; the Windows gate is dbt parse plus the unit suite, the VM gate is debug/compile/build plus the full suite | Accepted |
| D46 | 2026-12-18 | Schema tests are declared on core only; staging validation belongs to DQA in stage 7; unit-test expectations assert interval and join logic on subset columns, with key determinism gated by uniqueness tests and the stage-6 double-run | Accepted |
| D47 | 2026-12-19 | Synthetic generator (rpdw.synth) is stdlib-only and deterministic via random.Random(seed), fixed iteration order, ISO UTC timestamps and LF newlines; it emits one CSV per raw payload table plus a deterministic manifest, output gitignored under data/; the output schema is pinned to RAW_TABLES by a contract test; default scale stays well under the 10 GB cap. Defect injection is a later opt-in layer (5B) so the stage-6 ETL can gate on clean data before DQA exists | Accepted |
| D48 | 2026-12-19 | Defect injection is opt-in (--defects, default clean) so the stage-6 ETL gates on clean data before DQA exists (stage 7); six DAMA-tagged classes inject 50 defects on 50 distinct specimens via a separate seed-keyed RNG; the committed expected-defects manifest (docs/evidence/stage-05-expected-defects.json) is reconciled by unit tests at the reference config and anchors stage-7 quarantine counts; the clean path stays byte-identical to 5A | Accepted |
| D49 | 2026-12-19 | Audit attribution is a run-scoped ContextVar read by the writer (rpdw.audit), so writes raised inside helper functions are attributed to the run (D9); outside a run the client address is NULL, pinned as its own unit test; occurred_at_utc is assigned by the database default SYSUTCDATETIME(), never by the caller; the ETL run binding arrives with the landing in 6B | Accepted |
| D50 | 2026-12-19 | ETL landing (rpdw.etl): batch upsert anchored on uq_landing_batch_sha256; temp-table plus set-based MERGE on the declared natural keys; empty cells map to NULL only for *_utc columns (SQL Server casts '' to 1900-01-01) while empty codes stay empty so key matching remains idempotent; account and address derive from SUSER_SNAME()/CONNECTIONPROPERTY; fact_result gains the batch-watermark incremental predicate promised in 4B | Accepted |
| D51 | 2026-12-19 | audit.event is append-only and excluded from the double-run zero-delta comparison (landing_batch, raw payload and core are the idempotent surfaces); defect-mode landing is deferred to stage 7 because the raw MERGE requires unique natural keys per batch and duplicate_result deliberately violates that — surfaced, not hidden | Accepted |
| D52 | 2026-12-19 | pyodbc's executemany stub is partially unknown under strict mode (bare Sequence/Iterator/Generator); the bulk-insert cursor crosses through a single cast to a fully typed _BulkCursor Protocol (the D39 pattern), keeping every strict rule enabled and no diagnostic suppressed; cast is a runtime no-op so landing behaviour is unchanged | Accepted |
| D53 | 2026-12-19 | Raw lands what arrived, keyed by `(batch_id, source_row_ordinal)` added in revision 0003; the ordinal is the row's 1-based position in its source file, so duplicate business keys land and re-land with zero delta. Natural keys remain the business key staging deduplicates on. Resolves the defect-mode deferral recorded in D51 | Accepted |
| D54 | 2026-12-19 | The batch is one transaction rather than a commit per table; an abort rolls the whole batch back and writes one attributed `etl.load.aborted` audit row on a separate connection, so a failed load is recorded rather than silent | Accepted |
| D55 | 2026-12-19 | The revision-graph contract derives lineage by walking from the derived head to the single root; the literal revision count was the hardcoded-literal anti-pattern and would break on every new revision | Accepted |
