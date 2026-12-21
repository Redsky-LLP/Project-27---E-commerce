# P01 - Source-grounded completion candidate

Prepared 21 December 2026 using the supplied Set 04 v1.0.2 phase-review and
dual-repository templates (v1.3.6). This is a provisional developer handoff,
not the missing official 98 format, an independent reviewer decision, or
formal customer acceptance.

## Identity

| Field | Value |
|---|---|
| Project / phase | Fayis E-commerce / P01 - Catalogue, roles and stock foundation |
| Approved instructions repo / SHA | UNAVAILABLE; P00-GAP-001 retained |
| Supplied instructions | Sets 01-04 v1.0.2, P01 implementation feeder; archive checksums verified at entry |
| P00 accepted technical source | 14e174a8a731e456e355d2a8ec9430087cd51ab9 |
| P00 documentation reconciliation | a909133671086698d20d29e403c7d5e911a2c22b |
| Application repository | https://github.com/Redsky-LLP/Project-27---E-commerce |
| Phase authorization | Reviewer progression communicated; exact phase post/attributable owner reference outstanding |
| Execution disposition | AS WRITTEN, 12/12; no scope split |
| Final tested application SHA / current CI | Pending clean commit and final execution; recorded in separate post-commit review manifest |
| Direct diff / final Repomix | Pending final commit; include actual paths, exclusions, hash and coverage |
| Entry Repomix | 27/27 selected source files, 100% selected file-path coverage; see PHASE_ENTRY.md |
| Independent P01 reviewer decision / date | NOT_YET_PROVIDED |

The intended implementation satisfies the P01 synthetic catalogue, roles
and stock foundation at the developer-validated checkpoint. No production
deployment, real merchant policy or commercial release acceptance is claimed.

## Acceptance evidence matrix

Status below is the latest developer execution checkpoint; final exact
candidate execution and reviewer verification remain outstanding. Source
locations are paths and function/test names so they can be checked against
the exact final revision, not inferred from screenshots.

| Requirement / gate | Owning source and validation | Observed developer result | Evidence level / checkpoint status | Formal reviewer status |
|---|---|---|---|---|
| BR-002 / VA-002 | catalogue/models.py Product Variant AttributeDefinition ProductMedia; catalogue/services.py normalize_attributes and _change_publication; catalogue/views.py image; catalogue/test_publication.py | Furniture and apparel published with distinct typed attributes, collections, INR regular prices, two ready media links; negative publication/price paths and stale/replay tests passed | Developer-reported logs and actual published catalogue screenshot; PASS | NOT_VERIFIED |
| BR-003 / VA-003 | catalogue/import_services.py _validate_rows preview_import commit_import; catalogue/models.py ImportBatch ImportRow and unique SKU; catalogue/test_import.py | Mixed CSV 7 rows, 2 committed, 5 rejected; separate replay rejected all 7 without duplicate logical SKU; exact retry and concurrent same-SKU tests passed | Developer-reported logs and preview screenshot; PASS | NOT_VERIFIED |
| BR-004 / VA-004 | catalogue/stock_services.py adjust_stock apply_import_opening _post; catalogue/models.py StockLedger and Variant; catalogue/test_stock.py | Ledger-backed 5+2=7 and 10; total 17, 3 events; missing reason, negative/excess quantity, denied writes and concurrency checks passed | Developer-reported log readback and staff stock 403 screenshot; PASS | NOT_VERIFIED |
| BR-005 / VA-005 | accounts/services.py require_grant change_staff_grant; accounts/views.py merchant_roles; accounts/test_grants.py; catalogue/tests.py test_product_edit_allowed_then_revoked_on_same_staff_session | 3 staff edits; owner revocation audit, same session edit denial, staff role POST denied; unsupported grant requests rejected. Direct absent refund/export HTTP path regression added for final candidate, not yet executed | Developer-reported PASS for executed role tests; remaining direct route test NOT_RUN | NOT_VERIFIED |
| BR-031 / VA-031 | catalogue/models.py Category Collection Product; catalogue/services.py _validate_tree and _apply; catalogue/tests.py | Chairs moved within Furniture branch to Seating; stable product and collection refs; protected deletion/cycle/concurrent move tests passed | Developer-reported logs; PASS | NOT_VERIFIED |
| GC-01-01 | catalogue/test_import.py test_gc_01_01_mixed_file_replay_and_stock_revocation; import and stock services, grant locking | No authoritative mutation on preview; 15 imported units, denied/revoked batch leaves balances unchanged, no duplicate ledger effects; mixed browser workflow reconciles 17 final on-hand | Developer-reported logs and final DB readback; PASS | NOT_VERIFIED |

Full pre-handoff regression: 77/77 PASS on actual PostgreSQL, including
6 unchanged P00 tests. Final targeted absent-route test is additional,
so the exact candidate has 78 expected tests pending execution. See
VALIDATION_EVIDENCE.md for commands, actual outputs, and evidence limitations.

## Implementation and validation boundaries

- Additive Django apps and migrations: accounts.0001; catalogue.0001-0004.
  Preserve P00 preview, health, seed, stack pins, DB role separation, Compose
  and CI workflow. Dockerfile copies new apps; config registers apps and
  merchant routes.
- Explicit scope, audit, draft/publication, normalized SKU, typed attributes,
  media, staged import and serialized stock changes proved against synthetic
  PostgreSQL. No real merchant user, storefront journey, cart, reservation,
  checkout, payment, commercial billing, refund, customer export or deployment.
- The restricted synthetic allowances do not resolve D01 or D03. D05 and D07
  production policy remains at the owning gates. See SCOPE_AND_DECISIONS.md.
- UI was observed in actual local browser runs; remaining screenshot content,
  responsive/keyboard verification and independent reviewer inspection must
  be confirmed. No external proprietary design copied; optional UI consistency
  and list filtering are review findings only.
- Retain unresolved P00 evidence/governance gaps with updated source/CI review
  disposition already in the P01 entry gap register. P01 additions are
  evidence/quality items and a final negative-route validation action, not
  fabricated technical sign-off.
- Do not claim a final test pass until final regression runs; if a critical
  integrity, authorization or current-scope failure is found, correct it
  before requesting acceptance.

## Review handoff

The developer will attach the exact tested commit, direct diff from P00,
final clean test log, remote CI, sanitized scoped Repomix/manifest and
execution/screenshots/row/DB evidence in a separate review evidence
repository. The evidence repository and application must be accessible
through the review mechanism during the approved review window, subject
to owner approval and security checks. The final external review report
must record actual SHA, hashes and links after they exist; do not store
a self-referential application Git SHA in this candidate file.

Current recommendation: pending final candidate verification and reviewer
decision. BR/VA/GC technical evidence is developer-reported; P01 is not
formally accepted and P02 is not authorized by this record.

The current approved phase remains authoritative; neither UI references nor
reviewer improvement suggestions authorize changes to the architecture, code
contracts or future phase placement. Business acceptance, release and
activation remain separate decisions.
