# Fayis E-commerce · P03 delivery, cart pricing and reservation

The accepted P00 technical foundation provides a Django 5.2 modular monolith,
PostgreSQL 17, Gunicorn, Docker Compose, a four-row synthetic preview seed,
liveness/readiness and CI smoke checks. P01 adds isolated synthetic merchant
authentication, explicit staff permissions, catalogue and category management,
pricing/publication/media, staged CSV imports and audited variant stock.
P02 adds a synthetic, published-only storefront at `/shop/`: category and
collection browsing, search/filter/sort/pagination, ready product images,
exact SKU and specifications, regular/active-sale display, locally scoped
session selection intent, page metadata and canonical URL discovery.

P03 adds exact selected-SKU delivery PIN checks, owner-only manual
versioned scoped rules, session-owned cart quantities, current server quote
calculation and explicit confirmation, and PostgreSQL-guarded synthetic
stock reservations with replay-safe release and expiry. The P02 one-unit
advisory intent route remains compatible; the storefront now offers the
separate authoritative synthetic cart. Merchant accounts and policy rules
require explicit provisioning in a disposable synthetic environment; the
P00 seed and P03 migrations do not create delivery coverage or holds.

This is a review candidate, not a production or commercial release.
D04/D05 business-policy approvals are outstanding. Only restricted fixture
arithmetic and delivery examples are used; pickup and bulk PIN import are
withheld. No order creation, stock consumption, payment execution,
authoritative checkout submission, refund, customer export, carrier call
or fulfilment activation.

- Accepted P00 technical SHA: `14e174a8a731e456e355d2a8ec9430087cd51ab9`.
- P00 reconciliation SHA: `a909133671086698d20d29e403c7d5e911a2c22b`.
- P00 provenance and historical evidence: [docs/p00](docs/p00/).
- P01 entry, scope, results and outstanding obligations: [docs/p01](docs/p01/).
- P01 review handoff: [P01 completion report](docs/p01/P01_COMPLETION_REPORT.md).
- Accepted P01 technical SHA for bounded P02 progression:
  `0011d05d257b635ad249540b7b18f155142d09fc`.
- P02 authorization boundaries, entry and validation: [docs/p02](docs/p02/).
- P02 completion candidate: [P02 completion report](docs/p02/P02_COMPLETION_REPORT.md).
- Accepted P02 technical SHA for bounded P03 progression:
  `2036b175824db2895ae0f97c6d337f85ed39f748`.
- P03 entry, decisions, gaps and validation: [docs/p03](docs/p03/).
- P03 developer handoff: [P03 completion report](docs/p03/P03_COMPLETION_REPORT.md).
- Governing instructions: supplied Sets 01-04 v1.0.2; authoritative repository,
  approved SHA and attributable approval link remain open under inherited gaps.

The original starter is preserved by the root baseline commit and
`SHA256SUMS`. The final immutable P03 source/evidence identity belongs in the
separate post-commit review evidence manifest. Prior P00-P02 evidence is
retained without rewriting accepted technical source.

## Security boundaries

- PostgreSQL is not published to the host.
- The web port binds to loopback only.
- `fayis_bootstrap` initializes the disposable database only.
- `fayis_migrator` owns schema changes and application tables.
- `fayis_app` can perform required row DML but cannot create schema objects,
  truncate tables or administer roles/databases.
- `fayis_test` can create disposable Django test databases but is not a
  superuser or role administrator.
- Secrets are generated locally into ignored `.env`; no real credentials or
  customer records belong in this repository.

## Preserved P00 preview and regression run

PowerShell:

```powershell
.\scripts\new-local-env.ps1
docker compose config --quiet
docker compose build
docker compose up -d db
docker compose run --rm migrate
docker compose run --rm app python manage.py seed_demo
docker compose run --rm app python manage.py seed_demo
docker compose run --rm app python manage.py verify_db_grants --exercise-denied-ddl
docker compose --profile test run --rm test
docker compose up -d app
Invoke-WebRequest http://127.0.0.1:8000/health/live/ -UseBasicParsing
Invoke-WebRequest http://127.0.0.1:8000/health/ready/ -UseBasicParsing
```

The expected second seed output reports `unchanged=4` and `total=4`. Use
`docker compose down --volumes --remove-orphans` to destroy the isolated data.
The environment generator refuses to overwrite an existing `.env`.
Destroy only a verified disposable project, not data belonging to another
Compose project. The separate P01 review driver provisions synthetic merchant
fixtures; see the P01 validation evidence for its invocation and boundaries.

## P02 synthetic storefront review

After migration and explicit synthetic fixture provisioning, open
`http://127.0.0.1:8000/shop/` (or the isolated demonstration's configured
loopback port). The P00 preview remains at `/`. The published-only XML sitemap
is at `/sitemap.xml`. Public metadata, aliases, and scheduled sale display are
bounded synthetic behaviors only. Existing unscheduled P01 reductions do
not become active during migration.

The external P02 review driver creates an isolated demonstration, verifies
fixture counts and current state, and supports category reparent and
expired-schedule review through the owning catalogue service. Preserve
its actual output and browser evidence; do not seed real merchant data.
See [P02 validation evidence](docs/p02/VALIDATION_EVIDENCE.md) for exact
commands, observed checkpoint results, fixture isolation and limitations.

## P03 restricted synthetic review

Product delivery checks and the session cart are under `/shop/`; view the
cart at `/shop/cart/`. Merchant owner rules are at
`/merchant/catalogue/delivery/`. Exact six-digit rules use variant,
product, unique applicable category, then store scope; explicit denial,
missing and ambiguous rules block. Cart quote eligibility requires one
shared effective rule revision for every line, current stock and current
server-derived amounts. An old quote is never automatically confirmed.
Synthetic inclusive amounts have zero additional fixture tax, no
statutory billing or live delivery promise. Holds change reserved rather
than on-hand stock and expire at a five-minute technical maximum capped
by quote expiry; overdue holds remain protected until processed. The
guarded internal `expire_shop_reservations --limit 100` command can process
due holds repeatedly without duplicate release. No production scheduler
is enabled.

The external isolated P03 demo driver creates explicit temporary synthetic
fixtures, supports authorized schedule repricing, hold/expiry readback and
cleanup, and records its exact candidate identities. No reusable demo
credentials or secret configuration belong in source or evidence. See
[P03 validation evidence](docs/p03/VALIDATION_EVIDENCE.md). The demo is
not a substitute for independent visual review or the final tested SHA.

## Evidence boundary

The tracked GitHub Actions workflow is the required remote CI definition.
Local execution can establish CI-equivalent evidence; it is not a remote CI
run. The earlier `VERIFICATION.md` is historical starter-supplier evidence and
does not replace validation against the exact current Git revision.
