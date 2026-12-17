# P00 validation evidence

Evidence window began 16 December 2026 at 20:30 IST
(`2026-12-16T15:00:51Z`). Commands were executed from the local greenfield
repository against the isolated Compose project `fayis-p00-validation`.

The exact post-commit repetition and final tested SHA are recorded in the
ignored phase artifact `artifacts/p00/validation-<sha12>.md`. This tracked file
records the candidate implementation evidence without creating a circular
commit-to-evidence dependency.

## Environment

| Component | Actual value |
|---|---|
| Host | Windows; timezone Asia/Calcutta |
| Docker CLI/Engine | 29.9.2 |
| Docker Desktop | 4.97.0 (244584), Linux/amd64 engine |
| Docker Compose | v5.6.1 |
| Python image/runtime | pinned digest; Python 3.12.16 |
| PostgreSQL image/runtime | pinned digest; PostgreSQL 17.12 |
| Application image | `sha256:7a47f5ddf5c35b792c84cbdccddb1138749aa5f76c748560fc9d442e3e9064dc` |
| Database exposure | no host port |
| Application exposure | `127.0.0.1:18080` locally (`8000` was already occupied by an unrelated process) |

## Candidate execution results

All command results below are developer-reported unless another evidence class
is stated.

| Check/command | Actual result |
|---|---|
| Verify starter `SHA256SUMS` | PASS — 26/26 listed files matched; artifact-verified |
| `docker compose config --quiet` | PASS; all-profile services: `db`, `app`, `migrate`, `test` |
| `docker compose build --no-cache` | PASS; exact dependencies installed; `pip check`: no broken requirements |
| Fresh `docker compose ... up -d db` | PASS; PostgreSQL 17.12 healthy; new project volume |
| Role bootstrap | PASS; app/migrator non-superuser/no CREATEDB/no CREATEROLE/no replication; test role CREATEDB only |
| `docker compose ... run --rm migrate` | PASS; `preview.0001_initial` applied as `fayis_migrator` |
| First `seed_demo` | `created=4 updated=0 unchanged=0 deleted=0 total=4` |
| Second `seed_demo` | `created=0 updated=0 unchanged=4 deleted=0 total=4` |
| Independent SQL readback | count `4`; SKUs `grove-side-table`, `juniper-sofa`, `lumen-reading-lamp`, `moss-coffee-set` |
| `manage.py check` | PASS — no issues |
| `makemigrations --check --dry-run` | PASS — no changes detected |
| `showmigrations --plan` | `[X] preview.0001_initial` |
| `verify_db_grants --exercise-denied-ddl` | PASS; runtime owns neither DB nor table; DML allowed; CREATE TABLE/CREATE ROLE/TRUNCATE/REFERENCES/TRIGGER denied |
| Django/PostgreSQL tests | PASS — 6 tests, 0 failures; test DB created/migrated/destroyed |
| Container status | app and DB healthy; app non-root UID/GID 999; read-only root filesystem |
| Liveness/readiness healthy | HTTP 200; `{"status":"alive"}` and `{"status":"ready"}` |
| DB stopped adverse path | liveness HTTP 200; readiness HTTP 503 with redacted `{"status":"unavailable"}`; recovery returned 200 |
| Public root GET | HTTP 200 |
| POST `/`, `/health/live/`, `/health/ready/` | HTTP 405 for all three |
| `.env` overwrite attempt | Expected failure; generator refused to overwrite existing file |
| Secret pattern scan | No private key, AWS key, live Razorpay/Stripe token or Slack token pattern found |
| Image-context check | `.env`, `docs` and `scripts` absent from runtime image; no DB/Django secrets baked into image environment |
| `git diff --check` | PASS |

`manage.py check --deploy` was also observed. It returned advisory warnings for
HSTS, SSL redirect and secure CSRF cookies because P00 intentionally serves
loopback HTTP and has no TLS/deployment authorization. These are not hidden or
treated as a production pass. The normal P00 system check is clean.

## Automated test coverage

The six tests exercise:

1. deterministic seed replay and database/template readback;
2. fixture value restoration and pruning of an unexpected row;
3. empty state;
4. liveness/readiness success;
5. redacted readiness failure; and
6. production-like CSRF enforcement with POST rejected by the safe-method
   contract.

The database grant command additionally exercises an actual denied
`CREATE TABLE` statement using `fayis_app`.

## CI evidence

`.github/workflows/baseline-smoke.yml` contains the same pinned-image migration,
seed, count, grants, tests, endpoint and secret-scan sequence. Its action is
pinned to an immutable checkout commit. The sequence was executed locally with
Docker Compose. At the time of candidate execution, no authorized remote
repository existed and remote GitHub CI was `UNAVAILABLE`. The local
CI-equivalent evidence is not represented as a remote run.

Subsequent remote CI evidence is recorded in the post-review reconciliation
section below.

## Failures and corrective actions

| Observation | Correction and result |
|---|---|
| Windows PowerShell lacked static `RandomNumberGenerator.Fill` | Used cross-version `RandomNumberGenerator.Create().GetBytes`; environment creation passed |
| An `internal`-only Docker network did not activate the published loopback mapping | Recreated a project-scoped bridge; DB remained unpublished and app mapped only to `127.0.0.1` |
| Host port 8000 belonged to an unrelated process | Left it untouched and used `APP_PORT=18080` for local evidence |
| Live POST initially returned CSRF 403 before method dispatch | Marked strictly safe-only views CSRF-exempt and enabled CSRF-enforcing tests; live POST now returns 405 |

The first synthetic validation volume was destroyed during the network
correction. It contained no user or production data. Final evidence uses a new
volume initialized after the correction.

## Formal validation status

| ID | Technical result | Formal status | Limitation |
|---|---|---|---|
| BR-001 | Foundation and isolated run demonstrated | NOT_VERIFIED pending reviewer | Approved instructions Git SHA and independent reviewer verification outstanding |
| VA-001 | Greenfield artifact, local Git lineage, build/seed and gaps recorded | BLOCKED for formal PASS | Exact approved instructions Git SHA and attributable approval record unavailable |
| GC-00-01 | Compose/PostgreSQL migration, seed replay, count, health, grants, tests and local CI-equivalent PASS | BLOCKED for formal PASS | Approved instructions repository linkage and independent verification of reported remote CI remain outstanding |

No formal Product Owner acceptance, production readiness or release authority
is claimed.

## Post-review evidence reconciliation - 17 December 2026

The historical candidate execution results above remain unchanged.

### Final tested application revision

- Tested SHA: `14e174a8a731e456e355d2a8ec9430087cd51ab9`
- Application repository: https://github.com/Redsky-LLP/Project-27---E-commerce
- Branch: main
- Local and remote tested SHA match: developer-verified.

### Existing final validation artifacts

- `artifacts/p00/validation-14e174a8a731.md`
- `artifacts/p00/validation-14e174a8a731.log`
- `artifacts/p00/repomix-p00-14e174a8a731.json`
- `artifacts/p00/repomix-manifest-14e174a8a731.json`

### Snapshot integrity

| Check | Result |
|---|---|
| Manifest tested SHA | Matches final tested application revision |
| Expected source files | 27 |
| Packed source files | 27 |
| Selected source coverage | 100% |
| SHA-256 comparison | PASS |
| Evidence classification | Developer-verified |

Snapshot SHA-256:
`039b22ac74b76fb76fe83a15e3efa5e441f54dbe269dc2b5b563fe1e4977f5b1`

### Subsequent remote CI evidence

- Remote GitHub Actions result: reported successful.
- Workflow: https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/49850127664
- PostgreSQL smoke test job: https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/49850127664/job/153606814389
- Independent reviewer access and verification: PENDING.

The reported remote CI result is separate from the historical local
CI-equivalent execution evidence.

### Evidence preservation

No application tests have been repeated for this documentary reconciliation.
No existing validation artifacts or Repomix snapshots have been regenerated.

Subsequent documentation-only commits must not be represented as the exact
application revision previously tested.

### Current formal disposition

P00 technical completion has been acknowledged by the reviewer.

Formal review disposition: CORRECTIONS REQUIRED.

BR-001, VA-001 and GC-00-01 formal acceptance remains pending independent
verification and applicable maintainer governance confirmations.

P00 closure, P01 authorization and production release remain unauthorized.
