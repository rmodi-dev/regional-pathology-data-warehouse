# Stage 2 — SQL Server Express connection evidence

All data is synthetic. Observed output only; CI facts read from the GitHub API.

## Engine identity (VM, over the loopback bind)

```text
$ uv run python scripts/smoke_sql.py
pyodbc-smoke: OK
version: Microsoft SQL Server 2022 (RTM-CU28-GDR) (KB5133578) - 16.0.4335.5 (X64)
edition: Express Edition (64-bit)
database: master
```

## Integration suite (VM, real SQL Server)

```text
$ uv run pytest tests/integration -m integration
collected 3 items
tests/integration/test_sql_connection.py ...                             [100%]
3 passed in 0.04s
```

## Authoring path proof (Windows host, SSH local-port-forward over the tailnet)

```text
> Get-OdbcDriver -Name "*SQL Server*"
Name      : SQL Server                        Platform : 32-bit
Name      : ODBC Driver 18 for SQL Server     Platform : 32-bit
Name      : SQL Server                        Platform : 64-bit
Name      : ODBC Driver 18 for SQL Server     Platform : 64-bit

> ssh -N -L 1433:127.0.0.1:1433 rpdw@rpdw-u2604-a01     # left running

> Test-NetConnection -ComputerName 127.0.0.1 -Port 1433
ComputerName     : 127.0.0.1
RemoteAddress    : 127.0.0.1
RemotePort       : 1433
InterfaceAlias   : Loopback Pseudo-Interface 1
SourceAddress    : 127.0.0.1
TcpTestSucceeded : True

> uv run python scripts/smoke_sql.py
pyodbc-smoke: OK
version: Microsoft SQL Server 2022 (RTM-CU28-GDR) (KB5133578) - 16.0.4335.5 (X64)
edition: Express Edition (64-bit)
database: master
```

No TDS port is published to any public interface; the warehouse is reachable only through this forward (ADR 0005).

## CI observations

| Run | Commit | Hygiene | Integration |
| --- | --- | --- | --- |
| [#20](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50279655958) | 4f18274d | success | skipped |
| [#21](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50287594952) attempts 1 and 2 | ea5cfb18 | success | skipped |
| [#22](https://github.com/rmodi-dev/regional-pathology-data-warehouse/actions/runs/50291466580) | 03919ed5 | success | **success** |

Run #22 integration steps, all `success`: Install Microsoft ODBC Driver 18; Sync from the committed lockfile; Generate a single-use SA password; Start ephemeral SQL Server; Wait for SQL Server to accept connections; Integration suite; Stop ephemeral SQL Server. The SA password is generated per run and masked with `::add-mask::`; no SQL credential is stored in the repository.

## Defects found and resolved

**1. SA credential mismatch (`18456`, state 8).** The server log showed repeated `Login failed for user 'sa'. Reason: Password did not match that for the login provided.` The SA password is fixed when the data volume is first initialised; editing `.env` afterwards does not change it. Resolved by reinitialising the volume (`docker compose down -v` then `up -d`) so the instance initialises with the current `.env` password. The fresh log shows a clean first initialisation and no `18456` entries.

**2. ODBC hostname stall (`HYT00`).** With the container healthy and the credential correct, connections still timed out. A probe matrix isolated the cause:

```text
getent ahosts localhost        -> 127.0.0.1 only
ss -tln | grep 1433            -> 127.0.0.1:1433 LISTEN
TCP 127.0.0.1 / localhost      -> OK / OK   (::1 refused; the bind is IPv4-only)
ODBC 127.0.0.1 Encrypt=yes/no  -> OK 1 / OK 1
ODBC localhost  Encrypt=yes/no -> HYT00 login timeout / HYT00 login timeout
```

Network, bind, credential, driver and TLS posture were all proven good; the failure was confined to passing the hostname `localhost` to ODBC Driver 18. Resolved by defaulting the client to the explicit IPv4 loopback that the compose bind publishes, pinned by a unit test. The same default is what makes the CI integration suite pass against its ephemeral server.

**3. Driver absent on the pre-existing VM.** The stage-1 VM was provisioned before the ODBC driver entered the bootstrap, and cloud-init runs once per instance-id. Resolved by running `rpdw-install-mssql-tools.sh` once on the VM; `odbcinst -q -d` then lists `[ODBC Driver 18 for SQL Server]`. Future VMs install it during bootstrap.
