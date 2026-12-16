# P00 authorization and working decisions

## Authorization record

- Phase: P00 — Baseline and Project Authorization
- Requirement/checks: BR-001, VA-001 and GC-00-01
- Execution: AS WRITTEN; six-axis score 6/12; no split or scope change
- Product Owner approval: communicated through the reviewer in the current
  project thread on 16 December 2026
- Product Owner/reviewer names and formal approval URL: UNAVAILABLE
- Instructions repository URL and approved Git SHA: UNAVAILABLE
- Application remote URL: UNAVAILABLE; local greenfield Git repository only
- Authorized source: `Fayis_Ecommerce_P00_Baseline_v0.1.0.zip`, SHA-256
  `bbf20c3d75268de2b1b3f94e88d0f87bc012c893108c7a6222835792eea02d5e`
- Publication/deployment/live use: NOT AUTHORIZED

The approval communication authorizes isolated P00 implementation. Missing
identity, URL and repository evidence remains a documentary provenance gap and
must not be inferred from this record.

## Six-axis assessment

| Axis | Score | Basis |
|---|---:|---|
| Domain | 0 | Infrastructure baseline; no commerce behavior |
| Change surface | 2 | New repository, runtime, database, CI and evidence |
| Data/integrations | 1 | One isolated PostgreSQL boundary; no providers |
| Dependency/recovery | 1 | Pinned containers and disposable volume |
| Role/workflow breadth | 0 | No application identity or commercial workflow |
| Validation burden | 2 | Provenance, build, grants, seed, health and CI smoke |
| Total | **6/12** | Execute AS WRITTEN |

## D01–D09 working P00 fallback dispositions

These are the governing documents' restricted synthetic fallbacks, not
fabricated final merchant-policy decisions. Later owning gates require their
named owners and formal evidence.

| Decision | P00 working disposition | Later affected gate |
|---|---|---|
| D01 | Single-store baseline; synthetic identities only; no real users | P01 |
| D02 | Python 3.12, Django 5.2.20, PostgreSQL 17, Docker Compose and Gunicorn; local greenfield source | P00 |
| D03 | Synthetic catalogue; 1,000/5,000/20 remain measurement hypotheses | P01/P07 |
| D04 | Restrictive exact synthetic allow/deny only; ambiguity rejected | P03 |
| D05 | Synthetic arithmetic only; no statutory or live-billing claim | P03–P06 |
| D06 | Fake/sandbox evidence only; no live credentials or charges | P04 |
| D07 | Isolated local Docker only; no hosting/deployment authorization | P07 |
| D08 | Synthetic sink only; no outbound customer communication | P05–P07 |
| D09 | No installation promise or workflow in P00 | P05 |

## P00 boundary

Only baseline persistence, health, role grants, documentation and validation
are authorized. No production UI, application authentication, catalogue CRUD,
cart, checkout, delivery engine, payment, orders, reporting, deployment or
public publishing is included.
