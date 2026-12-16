# Fayis E-commerce · P00 baseline

This repository is the isolated BR-001 greenfield foundation. It provides a
Django 5.2 modular monolith, PostgreSQL 17, Gunicorn, Docker Compose, a
deterministic four-row synthetic seed, liveness/readiness endpoints and a CI
smoke definition. It does not implement authentication, catalogue management,
cart, checkout, payments, fulfilment or any other commercial feature.

The original starter is preserved by the root baseline commit and
`SHA256SUMS`. Current provenance and limitations are recorded under
[`docs/p00`](docs/p00/).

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

## Fresh local run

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

## Evidence boundary

The tracked GitHub Actions workflow is the required remote CI definition.
Local execution can establish CI-equivalent evidence; it is not a remote CI
run. The earlier `VERIFICATION.md` is historical starter-supplier evidence and
does not replace validation against the exact current Git revision.
