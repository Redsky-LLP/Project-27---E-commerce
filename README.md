# Fayis E-commerce · P02 storefront browsing

The accepted P00 technical foundation provides a Django 5.2 modular monolith,
PostgreSQL 17, Gunicorn, Docker Compose, a four-row synthetic preview seed,
liveness/readiness and CI smoke checks. P01 adds isolated synthetic merchant
authentication, explicit staff permissions, catalogue and category management,
pricing/publication/media, staged CSV imports and audited variant stock.
P02 adds a synthetic, published-only storefront at `/shop/`: category and
collection browsing, search/filter/sort/pagination, ready product images,
exact SKU and specifications, regular/active-sale display, locally scoped
session selection intent, page metadata and canonical URL discovery.

This is a review candidate, not a production or commercial release.
There is no authoritative cart, reservation, PIN validation, checkout,
payment, refund, customer export or fulfilment implementation. The P02
session intent is one advisory SKU selection; it is not a quote or stock
reservation. Merchant accounts are synthetic
and must be provisioned explicitly in an isolated environment; the P00 seed
does not create them.

- Accepted P00 technical SHA: `14e174a8a731e456e355d2a8ec9430087cd51ab9`.
- P00 reconciliation SHA: `a909133671086698d20d29e403c7d5e911a2c22b`.
- P00 provenance and historical evidence: [docs/p00](docs/p00/).
- P01 entry, scope, results and outstanding obligations: [docs/p01](docs/p01/).
- P01 review handoff: [P01 completion report](docs/p01/P01_COMPLETION_REPORT.md).
- Accepted P01 technical SHA for bounded P02 progression:
  `0011d05d257b635ad249540b7b18f155142d09fc`.
- P02 authorization boundaries, entry and validation: [docs/p02](docs/p02/).
- P02 completion candidate: [P02 completion report](docs/p02/P02_COMPLETION_REPORT.md).
- Governing instructions: supplied Sets 01-04 v1.0.2; authoritative repository,
  approved SHA and attributable approval link remain open under inherited gaps.

The original starter is preserved by the root baseline commit and
`SHA256SUMS`. The final immutable P02 source/evidence identity belongs in the
separate post-commit review evidence manifest. P01 historical evidence is
retained without rewriting its accepted technical source.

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

## Evidence boundary

The tracked GitHub Actions workflow is the required remote CI definition.
Local execution can establish CI-equivalent evidence; it is not a remote CI
run. The earlier `VERIFICATION.md` is historical starter-supplier evidence and
does not replace validation against the exact current Git revision.
