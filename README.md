# Fayis E-commerce · proposed P00 starter v0.1.0

**Governance:** Fayis E-commerce FDE Pack v1.0.2, RealRails FDE v1.3.6.  
**Scope:** P00 code scaffold, synthetic data and local runtime evidence.

This greenfield starter establishes a Django server-rendered page, PostgreSQL migration, idempotent synthetic seed, liveness/readiness, Docker/Gunicorn packaging and a CI smoke workflow. All four catalogue rows are invented fixtures. The synthetic listing model is temporary proof of persistence; P01 defines the approved customer catalogue model. Checkout, PIN policy, stock reservations, payments, access-control implementation and fulfilment are later phases. The separate HTML concept uses simulated state in memory and has no application connection.

## Establish the exact baseline

1. Resolve with the Product Owner whether to use this proposed greenfield starter or an authorized existing repository. Establish instructions repo/approved SHA, code repo/accepted starting SHA, phase post, approval and reviewer. This ZIP is an artifact and has no upstream or tested Git commit.
2. Keep customer material out of source and public evidence. Assign D01–D09 dispositions on P00. Retain the governing pack in the instructions repo and add a pinned pointer from the accepted application repository.
3. Create local configuration and run P00 only in an isolated synthetic environment. Record Docker, image and PostgreSQL versions. Never copy a real credential or customer dataset into the scaffold.

## Local Docker Compose

From the extracted source directory, create a fresh local-only configuration. The command refuses to overwrite an existing .env.

```sh
python - <<'PY'
from pathlib import Path
from secrets import token_urlsafe
with Path(".env").open("x") as handle:
    handle.write(f"DB_PASSWORD={token_urlsafe(30)}\nDJANGO_SECRET_KEY={token_urlsafe(54)}\nAPP_PORT=8000\n")
PY
docker compose config --quiet
docker compose up -d db
docker compose run --rm app python manage.py migrate --noinput
docker compose run --rm app python manage.py seed_demo
docker compose run --rm app python manage.py seed_demo
docker compose run --rm app python manage.py check
docker compose run --rm app python manage.py makemigrations --check --dry-run
docker compose run --rm app python manage.py test
docker compose up -d app
curl --fail http://127.0.0.1:8000/health/live/
curl --fail http://127.0.0.1:8000/health/ready/
```

Visit http://127.0.0.1:8000/ to observe the four seeded records. The test DB is disposable; the demo DB volume is kept by `docker compose down`. The web server binds locally and the DB service has no host port published. Use `APP_PORT` in .env to avoid a local port conflict. Supply secrets as environment variables for non-Compose execution; Django uses PostgreSQL only. The included CI workflow is a runnable template and is independently verified once installed in the authorized repository.

See [verification](VERIFICATION.md) for package-build evidence and [baseline handoff](P00_HANDOFF.md) for outstanding P00 acceptance controls.
