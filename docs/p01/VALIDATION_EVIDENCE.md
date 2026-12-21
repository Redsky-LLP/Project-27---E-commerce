# P01 developer validation evidence

## Provenance and checkpoint boundaries

Date: 21 December 2026. Developer-executed local Windows PowerShell,
Docker Compose, pinned Python 3.12-slim application image and PostgreSQL 17.
Django 5.2.20, Gunicorn; existing app, migrator and test database role split.
Fresh disposable projects for successive checkpoints, plus a separate
synthetic review project bound to loopback port 8011.

The assistant inspected developer-submitted logs and selected screenshots.
The independent P01 reviewer has not yet reproduced or accepted these
results. Checkpoint results apply to the then-current working source, not
to an uncreated final Git SHA. The final exact clean candidate must be
retested and bound to a post-commit manifest outside the application
repository. No circular self-SHA claim is made.

## Executed regression checkpoints

| Checkpoint | Actual PostgreSQL result | Disposition |
|---|---|---|
| Merchant session foundation | 13/13, 7.202s | PASS |
| Merchant grants | 24/24, 6.964s | PASS |
| Catalogue initial | 38 tests, failures | SKU whitespace normalization corrected |
| Catalogue corrected | 38/38, 12.313s | PASS |
| Publication initial | 50 tests, errors | Streaming response test cleanup corrected |
| Publication corrected | 50/50, 19.597s | PASS |
| Staged CSV | 64/64, 25.151s | PASS |
| Stock ledger and integrated GC-01-01 | 77/77, 32.073s | PASS |
| Final candidate with additional direct route negative test | Expected 78 tests, not yet executed | NOT_RUN |

Final pre-handoff stock checkpoint observed:
Docker build PASS, disposable DB healthy, accounts.0001 and catalogue.0001
through 0004 migrations applied, Django check had zero issues, migration
consistency reported No changes detected; database grants verified, including
denied create role/table under fayis_app. All 77 tests passed including six
preserved P00 preview/health/seed regression checks. Concurrent role,
catalogue tree, SKU, publication and stock operations were tested using
actual PostgreSQL sessions. Disposable checkpoint data was removed.

Retain the logged command sequence (Compose config --quiet, build app,
up -d --wait db, run migrate, check, makemigrations --check --dry-run,
showmigrations, verify_db_grants --expected-role fayis_app
--exercise-denied-ddl, --profile test run --rm -T test, down -v).
Do not publish local configuration, session cookies or credentials.

## Integrated review fixture and PostgreSQL readback

Separate disposable project: fayis-p01-demo-20261221-170427.
Review driver: P01_11_review_demo.py, SHA-256
855a5372da6756d921b9ede72d92f120e901afdb56f3033d0db66a047dcda6a6.
Run via Django shell with P01_DEMO_STAGE=seed, preview, snapshot, or verify.
The seed refuses nonempty merchant data; synthetic account passwords entered
interactively and not included in evidence. The driver is a separate review
artifact, not a runtime application feature.

| Observation | Actual developer readback |
|---|---|
| Initial synthetic fixture | 5 categories, 2 collections, 5 attributes, 2 drafts, 2 priced variants, 2 ready images, 0 stock and 0 ledger rows |
| CSV preview | 7 rows, 2 eligible, 5 rejected, 15 staged, 0 committed; 2 variants and 0 stock unchanged |
| CSV commit | Two committed rows, opening quantities 5 and 10; 5 rejected; 4 variants and 2 ledger events |
| New preview of same CSV | All 7 rejected; existing SKU/data retained; no new stock or variant |
| Staff catalogue edit | 3 successful product edits, grant history records revocation and regrant; final revocation revision 6, staff grants catalogue.view and stock.view only |
| Publication | Synthetic chair and shirt both published, two ready image links; observed in actual merchant catalogue |
| Stock adjustment | CHAIR-IMPORT-01 5 + 2 = 7, reason Synthetic stocktake; SHIRT-IMPORT-M 10; other two variants 0 |
| Final stock | 17 total, 3 ledger rows, ledger reconciles per variant; reserved=0 in P01 |
| Category move | Chairs parent Seating, under Furniture; product and collection references preserved |
| Final readback | FINAL READBACK PASS for all six VA/GC cases; 2 products, 4 variants, 5 categories, 2 collections, 5 attributes, 2 images, 33 catalogue audit rows |

The first validated preview remained uncommitted; a second batch of the
same fixture was successfully committed and a third newly staged batch
rejected duplicates. No authoritative mutations arose from the first
preview; exact-operation idempotency is separately covered by regression.
The developer restored the chair's seats attribute to 1 before publication
and revoked the temporarily regranted staff edit capability.

The final readback proves durable end state, not every negative HTTP
interaction. Negative/CSRF/conflicting/concurrent paths are supported
by the regression logs and browser artifacts, separately. The final
candidate adds a test for direct requests to representative absent refund
and customer export paths. This is not a new API contract and remains
NOT_RUN until the next full regression.

## Evidence inventory for the separate review repository

Developer listed these files in the local evidence directory (filenames
are the reported inventory, not yet a public or independently verified
manifest). Preserve the raw evidence; sanitize and hash before publication.

- publication-validation-20261221-163016.log
- csv-import-validation-20261221-164526.log
- stock-validation-20261221-165455.log
- demo-seed-20261221-170427.log
- demo-csv-preview.log
- demo-csv-committed.log
- demo-final-verification.log
- csv-committed-row-evidence.csv
- 01-owner-workspace.png; 02-staff-workspace.png
- 03-staff-edit-success.png; 04-staff-grant-revoked.png; 05-staff-edit-denied.png
- 06-csv-import-preview.png; 07-csv-import-committed.png (originally listed
  with duplicate .png extension; filename correction requested); 08-csv-import-replay.png
- 09-published-catalogue.png
- 10-stock-adjustment-success.png; 11-negative-stock-denied.png; 12-staff-stock-denied.png
- 13-category-reparent-success.png; 14-category-cycle-denied.png; 15-category-deletion-denied.png
- 16-mobile-catalogue.png; 17-mobile-stock.png
- 18-mobile-import.png and 19-keyboard-focus.png requested; capture and
  availability not yet verified at this document checkpoint.

Selected actual screenshots inspected: owner workspace, draft edit form,
staff revocation audit, staff edit 403, CSV preview, published catalogue
with both images, staff stock form 403. Other listed screenshot contents,
390px/desktop/keyboard checks and approved scripted browser runner
execution must be confirmed; do not call file listing independent UI
acceptance. No production assets, data or credentials may enter the
public review pack. Hash and scan both repositories and evidence files,
inspect screenshots and git history, and verify accessibility during the
authorized review window. Do not publish review-project.txt or credentials.

## Evidence still required for formal phase review

- Actual final tested SHA, complete real diff/path inventory and fresh
  sanitized code/config/test Repomix with file coverage, omissions, tool
  version and byte SHA-256.
- Final full PostgreSQL regression and actual GitHub Actions result at
  that SHA; no earlier candidate log represented as final-commit CI.
- Separate review evidence repository URL and exact evidence commit,
  accessible artifact links, checksum/secret scan, actual reviewer decision.
- Approved instructions repo/SHA, attributable decision/phase approvals,
  official 98 format and outstanding UI evidence disposition.

Keep the existing P00 results and gap history intact. A provisional
Set 04 template does not replace the outstanding official 98 format.
