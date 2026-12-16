# Starter build verification

Executed against an isolated local PostgreSQL 16.2 instance with Python 3.12 and the included requirements lock. This was pre-handoff verification of the supplied archive sources, separate from formal P00 acceptance.

| Check | Observed |
|---|---|
| Django system check | No issues |
| Migration drift | No changes detected |
| Fresh PostgreSQL migration | preview.0001_initial applied |
| Synthetic seed twice and independent SQL count | Both runs reconciled 4 fixture keys. Database had exactly 4 rows |
| Baseline PostgreSQL tests | 5 passed, 0 failures |
| Dockerfile / Compose / GitHub CI PostgreSQL 17 | Assets supplied; execution in the intended environment remains pending |
| Authorized repository lineage and P00 acceptance | Requires Product Owner decision and exact tested Git source |

The tests covered readback, empty state, liveness/readiness, redacted database failure and denied public write requests. No live configuration, payment or external endpoint was used.
