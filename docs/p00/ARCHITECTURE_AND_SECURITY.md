# P00 architecture and security baseline

## Runtime architecture

```text
host loopback :APP_PORT
          |
          v
  Gunicorn -> Django modular monolith
                    |
                    | runtime DML as fayis_app
                    v
              PostgreSQL 17

separate one-shot boundary:
  Django migrate --(fayis_migrator)--> PostgreSQL schema
```

The application and database share a private Compose network. PostgreSQL has
no host port. The application is the only loopback-published service. The
container filesystem is read-only except for a bounded `/tmp` tmpfs. Application
containers run non-root with all Linux capabilities dropped and
`no-new-privileges`. P00 has no media, scheduler, provider adapter or external
call.

## Database roles and baseline grants

| Role | Purpose | Allowed | Denied/limited |
|---|---|---|---|
| `fayis_bootstrap` | Fresh-volume initialization | Own database; create roles/grants | Never supplied to app/migration service |
| `fayis_migrator` | One-shot schema migration | CONNECT; USAGE/CREATE on `public`; owns migrated objects | No superuser, CREATEDB, CREATEROLE or replication |
| `fayis_app` | Runtime and synthetic seed | CONNECT; schema USAGE; SELECT/INSERT/UPDATE/DELETE and sequence use | No object creation, ownership, TRUNCATE, REFERENCES, TRIGGER or admin flags |
| `fayis_test` | Disposable Django test DB | CREATEDB for isolated test database | No superuser, CREATEROLE or replication |

`docker/postgres/init/001_roles.sh` runs only on a fresh database volume. It
sets default privileges for objects created by `fayis_migrator`. The runtime
verification command checks flags, owners, grants and an actual denied DDL
attempt. Reusing an old volume after changing grants is unsupported; recreate
the disposable volume and rerun validation.

## Health contract

- `/health/live/`: process/router liveness, independent of PostgreSQL.
- `/health/ready/`: performs a bounded application-table query. Database or
  migration failure returns a redacted HTTP 503 body.
- PostgreSQL's container healthcheck uses `pg_isready`; application readiness
  separately proves runtime authentication and schema read access.
- All public P00 routes accept safe methods only; POST receives HTTP 405.

## Secret and data handling

- `scripts/new-local-env.ps1` generates independent cryptographic secrets and
  refuses to overwrite `.env`.
- `.env`, caches and generated evidence are excluded from Git and build context.
- Compose requires every credential; there is no usable default password.
- Secrets remain environment values in this local-only baseline. A local Docker
  administrator can inspect container configuration; a deployment secret store
  is a later environment decision under D07.
- The four fixture rows are invented. No customer record, contact detail,
  payment credential or provider endpoint is accepted in P00.

## Threat model

| Threat | P00 control | Residual/next gate |
|---|---|---|
| Secret committed or printed | ignored generated `.env`, blank template, no secret output, source scan | Local Docker operator can inspect environment; D07 selects deployed secret store |
| Database privilege escalation | separated fixed roles, SCRAM authentication, no DB host port, verified grants/denied DDL | Bootstrap credential controls disposable environment and must remain local |
| Public mutation | safe-method decorators and 405 tests | Real authorization starts in P01 |
| SQL/injection or unsafe schema mutation | Django ORM, parameterized grant checks, runtime cannot create objects | Commercial inputs and services are later-phase concerns |
| Health endpoint disclosure | fixed status bodies; caught DB errors are redacted | Operational telemetry design belongs to later phases |
| Dependency/source drift | exact Python packages, image digests, action commit, Git lineage | Instructions Git SHA and remote source remain documentary gaps |
| Network exposure | loopback web bind, private internal network, no DB port | Deployment/TLS not authorized in P00 |
| Data drift/non-repeatable demo | atomic exact-state seed restores values and prunes extras | P01 replaces the temporary listing model |
| Resource exhaustion | 20-row read bound, DB timeouts, Gunicorn timeouts | Formal load targets remain D03/D07 decisions |
| Malicious/incorrect evidence | exact commands, statuses and artifact hashes; remote CI kept separate | Independent reviewer reproduction remains required |

## Consistency model

PostgreSQL is the sole P00 state authority. Django uses the database's default
`READ COMMITTED` isolation. Migration is an explicit one-shot operation owned
by `fayis_migrator`; the runtime role cannot alter schema. `seed_demo` executes
inside one transaction, keys rows by unique SKU, restores every fixture value
and removes non-fixture rows. A successful run therefore ends with exactly
four known rows; replay is idempotent and reports unchanged state.

Liveness does not imply data availability. Readiness requires a successful
query against the migrated application table. P00 has no distributed state,
external effects, payments, reservations or recovery claims. Future checkout,
stock and provider consistency rules are sketches only.

## Technical risk register

| Risk | Treatment/status |
|---|---|
| Init scripts only run for a fresh volume | Validation begins with a unique/disposable Compose project and destroys the volume afterward |
| Pinned digest availability for another architecture | Current evidence is linux/amd64; multi-architecture qualification is P07 |
| Environment secrets visible to local Docker administrator | Accepted local-development limitation; no shared/live credentials |
| Remote CI cannot be observed without an authorized remote | Workflow and local equivalent are tested; remote result remains unavailable |
| No backup/restore evidence in P00 | Disposable seed is reproducible; populated recovery is P07 |
