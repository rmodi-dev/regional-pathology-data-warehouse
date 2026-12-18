# Stage 3 — Alembic baseline evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Database creation and head (VM)

```text
$ uv run python scripts/ensure_database.py
database created: rpdw

$ uv run alembic upgrade head
(no console output; the logger configuration is a cosmetic item, see below)

$ uv run alembic current
0001_baseline (head)
```

The expected head is never written as a literal in the tests: it is derived from `ScriptDirectory.from_config(cfg).get_current_head()`.

## Integration suite (VM, real SQL Server)

```text
$ uv run pytest tests/integration -m integration
collected 5 items
tests/integration/test_migrations.py ..                                  [ 40%]
tests/integration/test_sql_connection.py ...                             [100%]
5 passed in 3.95s
```

The migration tests run on a scratch database they create and drop, so the round-trip never touches the working warehouse. They cover upgrade → schemas and tables present, and downgrade → base → upgrade again.

## Windows gates

```text
$ uv run pyright
0 errors, 0 warnings, 0 informations

$ uv run pytest tests/unit
collected 24 items
24 passed in 4.63s
```

## CI observation

[#24](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50300066292) on commit `09249c40`: hygiene `success`, integration `success`. Integration steps all green: Install Microsoft ODBC Driver 18; Generate a single-use SA password; Start ephemeral SQL Server; Wait for SQL Server to accept connections; Integration suite; Stop ephemeral SQL Server.

## Ownership boundary exercised

Alembic created the `raw`, `staging`, `core` and `audit` schemas and owns `raw.landing_batch` and `audit.event`. The `staging` and `core` schemas are empty at this stage by design: dbt owns the relations inside them (D7). `target_metadata` is `None`, so autogenerate cannot propose changes to dbt-owned objects.

## Open cosmetic item

`alembic upgrade head` emitted no console output on the VM. The migration is confirmed applied by `alembic current` and by the integration round-trip, so this does not affect correctness. Cause not yet established; it will be diagnosed rather than assumed, and any logging change will ship with its own gate.
