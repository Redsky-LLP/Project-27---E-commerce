# P02 validation evidence - developer checkpoints

Exact accepted predecessor: `0011d05d257b635ad249540b7b18f155142d09fc`. See PHASE_ENTRY.md for supplied entry artifact hashes and provenance. Final P02 tested SHA: pending. Independent reviewer decision: pending.

Initial checkpoint adds read-only public selectors and a product-associated synthetic image route while retaining existing P01 merchant commands and routes. No migrations, stock writes, checkout or actual storefront screens in this increment.

Planned actual PostgreSQL check on developer's isolated Compose test service:

- `docker compose -p <isolated-project> config --quiet`
- `docker compose -p <isolated-project> build`
- `docker compose -p <isolated-project> up -d --wait db`
- `docker compose -p <isolated-project> run --rm -T migrate`
- `docker compose -p <isolated-project> run --rm -T app python manage.py check`
- `docker compose -p <isolated-project> run --rm -T app python manage.py makemigrations --check --dry-run`
- `docker compose -p <isolated-project> --profile test run --rm -T test python manage.py test catalogue.test_public_reads --verbosity 2`
- `docker compose -p <isolated-project> --profile test run --rm -T test`

Focused tests exercise real P01 publication/withdrawal/archive, public product/variant/media selectors, sold-out visibility without stock change, public media GET/HEAD, cross-product/draft/archived/retired/unknown and missing-file denial, no public mutations or cache reuse across withdrawal, and unchanged merchant authentication/grants. The existing full suite must remain green. Do not run against the existing review demo or live data. Use disposable Compose project volumes only and retain redacted execution logs before cleanup.

| Validation | Status | Note |
|---|---|---|
| Initial read boundary regression | PASS (developer-executed) | 7/7 in 2.089s; full 85/85 in 27.262s, after test-stream correction |
| VA-006 | PASS (automated); browser NOT_VERIFIED | Published browse/direct visibility regression and HTTP readback pass; screenshot inventory reported |
| VA-007 | PASS (automated); browser NOT_VERIFIED | Two filtered pages and no-match readback pass; screenshot inventory reported |
| VA-008 | PASS (automated); browser NOT_VERIFIED | Exact SKU, intent, stock and denial tests/readback pass; screenshot inventory reported |
| VA-032 | PASS (automated); browser NOT_VERIFIED | Canonical metadata, aliases and sitemap regression/readback pass; screenshot inventory reported |
| VA-033 | PASS (automated P02 scope); browser NOT_VERIFIED | Active/exclusive-end/fallback tests and actual scheduled-expiry review pass; P03/P04 parity deferred |
| GC-02-01 | NOT_VERIFIED (full gate) | Technical HTTP/DB assertions PASS; 390px/desktop/keyboard file inventory reported; visual and approved runner verification outstanding |
| GC-02-02 | PASS (automated/service readback); browser NOT_VERIFIED | Tree/reparent, same canonical identity, current SKU and expiry assertions pass; screenshot inventory reported |

Reviewer-reproduced, artifact-verified, developer-reported, source-inferred and unavailable are separate classes. P01 reviewer acceptance is not P02 test evidence. Append actual executed commands, outputs, environment and exact tested commit at subsequent checkpoints; keep formal acceptance and release distinct.

## Checkpoint results - 22 December 2026

Developer-provided actual log `public-read-validation-20261222-140816.log`: initial build blocked by unavailable Docker Desktop Linux engine; tests NOT_RUN. Docker started, then `public-read-validation-20261222-141754.log` reached PostgreSQL test execution but failed with a closed connection after the first test manually closed a streaming response. Retain both logs as historical failed attempts. `P02_03a_streaming_test_fix.patch` consumes the Django client streams rather than directly closing responses; only the test class changed. No permission or publication assertion was removed.

Actual rerun `public-read-validation-20261222-161456.log` (isolated `fayis-p02-public-read-20261222-161456`): Compose/build/db/migrations PASS, Django system check no issues, no migration changes, seven focused tests PASS (2.089s), full PostgreSQL regression 85/85 PASS (27.262s), disposable environment cleaned up. Attached developer output inspected. Evidence type: developer-executed checkpoint, not independent phase acceptance; final exact P02 commit pending.

## Responsive browse checkpoint

Storefront `/shop/` reuses configured store name and published category/collection associations for bounded sections. Categories with no published descendants and collections with no published products have no public page in this synthetic fallback. Category paths use existing tree depth/node guardrails; product and category slugs remain independent of reparenting. Direct detail URL is initially read-only with ready images, regular variant price and stock indication; no sale activation, selected SKU action, cart, or checkout yet. Pagination starts with stable title/slug tie ordering (search, price and availability filters follow). Existing P00 preview remains at `/` with a storefront navigation link. No new migration, integration or production media. Scope remains AS WRITTEN; no reference-led functional expansion.

Eight planned `catalogue.test_public_browse` tests cover published home, tree/category and collection, product detail/direct denials, reparent and stable navigation, basic stable pagination, read-only HTTP and empty state. Run focused browse tests and full suite in isolated PostgreSQL. Actual browser 390px/mobile/desktop and keyboard screenshot evidence still required; no UI acceptance claim from templates or the prior test run.

Actual rerun `navigation-validation-20261222-162929.log` (isolated `fayis-p02-navigation-20261222-162929`): Compose/build/db/migrations PASS; Django system check no issues; no migration changes; combined 15 focused public-read/browse tests PASS (4.572s); full PostgreSQL regression 93/93 PASS (30.759s); disposable database/container/network/volume removed. Attached developer execution output inspected. PowerShell NativeCommandError/RemoteException wrappers around native Docker stderr progress are present in the log but the observed build, test and cleanup outcomes succeeded. This checkpoint is developer-executed, not independent reviewer or browser acceptance, and predates the final tested P02 commit.

## Search, filter, sort and pagination checkpoint

BR-007 / VA-007: search title/description or public sellable SKU/label on the same published-only listing scope (including category descendants and collections). Bound search to 100 characters, fixed page size 12, allowlisted sort/availability, fixed-point INR input with up to two decimal places, numeric page input bound, and no arbitrary store or page-size override. Invalid/repeated known filters show field errors and no results rather than broadening the query. The synthetic display contract is price range and price sort by the same visible product-card starting price; availability means at least one public sellable variant with positive on-hand (no holds in P01). Out-of-stock means no such variant. A product with multiple matching variants appears only once. Stable price ties use title and immutable slug; sort/page links serialize only validated filter values and preserve child/product pagination on category pages. No quote or stock promise; effective active-sale pricing and exact selected-variant intent belong to their later P02 checkpoints. Browser no-match and correction paths are provided but not yet inspected.

Eleven planned `catalogue.test_public_search` tests (expected focused 26, full 104) exercise search, publication/withdrawal, regular-price boundaries, stock transitions, tied ordering, filter persistence, scoped result/pager links, no-match, malformed/repeated/oversized and escaped input, bounded paging, and no public mutation. Run isolated PostgreSQL focused suite and full regression; actual outputs remain pending. No new models, dependency, merchant write, production data or checkout changes.

Actual rerun `search-validation-20261222-164421.log` (isolated `fayis-p02-search-20261222-164421`): Compose/build/db/migrations PASS; Django system check no issues; no migration changes; combined 26 focused public-read/browse/search tests PASS (10.423s); full PostgreSQL regression 104/104 PASS (39.106s); disposable environment removed. Attached developer output inspected. PowerShell still wrapped native stderr as RemoteException in parts of the log, but the observed tests and cleanup succeeded. Developer-executed intermediate evidence, not independent review or final exact-commit evidence.

## Product detail, exact SKU and guarded cart intent

BR-008 / VA-008: explicit server-rendered GET SKU selection links (no stale hidden SKU from an unsubmitted dropdown), selected regular-price/stock and typed configured product/variant specifications, linked ready public images, and warranty text only from a configured text `warranty` attribute. Product and selected-variant warranty statements are shown independently; missing warranty says information not provided, not a commercial term. This is a synthetic D03 fallback using the P01 attribute write contract and labels. No new attribute policy, field or migration. P01 proposed sale remains inactive until the BR-033 checkpoint.

An explicit CSRF-protected POST accepts only one normalized exact public SKU belonging to the current published product, with at least one on-hand unit at submission. Unknown/missing/duplicate/cross-product input is rejected with a safe correction; sold-out returns a conflict; direct draft/archived/withdrawn product returns not found. No raw DB identities, stock/price mutation, quote, reservation, cart quantity management, PIN, checkout or payment. The only state is one session-local selection (product slug, SKU, intended quantity of 1); repeat/replacement does not accumulate quantities. The no-cache/noindex readback resolves current publication/stock/price again, safely hides stale private selections, and never returns a different session's selection. P03 owns the authoritative cart, quantity handling and reservation; advisory P02 stock checks cannot promise future availability. No schema, external service or merchant-role changes.

Twelve planned `catalogue.test_public_detail` tests cover explicit selection and SKU/price/stock switch, typed details/warranty, generic invalid selection, exact intent/readback/no stock mutation, missing/forged inputs and sold-out/stale stock, draft/archive/withdrawal denial, receipt freshness/current price, session isolation and CSRF/method protections. Expected focused 38, full 116. Actual PostgreSQL and 390px/desktop keyboard browser evidence remain pending.

Actual rerun `product-detail-validation-20261222-170845.log` (isolated `fayis-p02-detail-20261222-170845`): Compose/build/db/migrations PASS; Django system check no issues; no migration changes; combined 38 focused public reads, browse, search and detail tests PASS (29.533s); full PostgreSQL regression 116/116 PASS (42.349s); disposable environment removed. Attached developer log inspected. As before, developer-executed intermediate test evidence is not independent review, final exact-commit or actual browser evidence.

## Regular / scheduled active sale display (next increment)

VA-033 / BR-033 synthetic fallback: additive migration `catalogue/0005_sale_window.py` adds nullable `sale_starts_at` and `sale_ends_at` and a database constraint accepting either both null or a complete ordered window for a valid lower price/revision. No data rewrite or activation default: accepted P01 proposed sale prices and existing CSV imports remain inactive. The unchanged P01 `variant.price` form fields/fingerprint stay replay-compatible; a new authorized price correction clears any previous window. The separate `variant.sale_schedule` command uses existing catalogue.view/catalogue.price authorization, draft-only modification, explicit reason, expected revision, operation identity, store lock, price/record/product revision increment and before/after audit. Both blank disables a schedule; a lower proposed INR price is needed to schedule. Existing publication grant and draft/archived restrictions remain unchanged.

Local configuration uses explicit Asia/Kolkata times and timezone-aware stored instants; active means start inclusive, end exclusive, public sellable SKU, positive INR regular and lower positive sale price, valid price revision and complete ordered window. The shared PostgreSQL price annotation fails back to regular for unscheduled, future, expired or invalid reductions. Product cards rank the minimum effective price using stable SKU tie-break for the corresponding original-price comparison (never cross-variant); price filters/sort use that same amount. Selected variant and session receipt re-read current effective price at an evaluated instant. Original price is crossed out only for a currently valid reduction; no sale amount or comparison for inactive offers. No checkout, taxes, quotes, payable price, reservation, refund or fiscal decisions; D05 and P03/P04 parity stay at their approved gates. This price-scheduling surface is limited to existing synthetic catalogue grants; no production authorization.

Twelve planned `catalogue.test_public_pricing` tests cover selected SKU active/proposed/future/expired states and precise start/end, current minimum and matching original price, tied price sort/filter and scoped navigation, current session readback after expiry, grant/revocation/stale/retry/audit, explicit local time, unchanged legacy fingerprint and price reset, invalid date/amount denial and regular fallback, disabling window, database constraints, published visibility and server clock/revision checks. Expected combined focused 50, full 128. Actual PostgreSQL, migration consistency and browser evidence pending. Preserve all P01 migration files and original historical evidence.

First execution of the sale checkpoint: developer log `sale-pricing-validation-20261222-174108.log`. Compose/build/PostgreSQL startup succeeded, but Django URL-system-check import stopped before migrations with Python SyntaxError (repeated `sale_ends_at__gt` keyword in `public_pricing.py`). No migration or test result claimed; disposable environment cleanup succeeded. Retain this failed-attempt log. `P02_08a_sale_window_expression_fix.patch` expresses the same ordered-window condition as `sale_starts_at__lt=F("sale_ends_at")` without a duplicate keyword. Actual Python source compilation with `compile(..., "exec")` was checked across the application copy; AST parsing alone was insufficient to detect this error. Rebuild and execute the full isolated migration + regression sequence; results pending.


Actual corrected run `sale-pricing-validation-20261222-174357.log` (isolated `fayis-p02-pricing-20261222-174357`): Compose/build/PostgreSQL startup PASS; all migrations including 0005 applied; Django system check no issues; migration consistency no changes; 50/50 focused tests PASS (22.169s), full PostgreSQL suite 128/128 PASS (49.215s); disposable environment removed. Actual developer output inspected. The historical failed attempt remains separate, and final exact-commit, populated-database migration upgrade and browser evidence are not inferred from this run.

## Canonical metadata, former public URLs, published-only sitemap

BR-032 / VA-032, GC-02-02: additive `0006_public_discoverability` adds blank-default title/description overrides to products/categories and a store-scoped former-slug record keyed by namespace and stable protected target FK. Defaults use the editable catalogue title/name and product description (bounded to 160 characters for the description; category description derived from its name/store). New separate metadata commands use existing view/edit or category manage grants; product metadata is draft-only. The original P01 create/edit payloads and operation fingerprints remain unchanged. No pre-existing slug or metadata is changed by the migration.

Within the reviewer-authorized synthetic-only fallback, separately confirmed owner-only URL changes require existing view and publish (product) or category manage (category) grants, a currently public target, explicit reason, expected revision, operation identity and the shared catalogue store lock. They atomically reserve the actual former canonical slug and change only the record slug/revision (stable PK, SKU, hierarchy, collection/media associations and stock remain intact). Existing canonical and former slugs cannot be reassigned even across later creates. Alias FKs are protected references for category deletion; aliases never contain external URLs or target aliases. Repeated operations return the original audited receipt. Former public detail URLs use an intentionally temporary no-cache local 302 with query parameters discarded, resolving only a currently public target; multiple former slugs redirect directly to the current canonical page, without chains. Draft, archived and hidden category targets return not found. Old media and mutation routes do not redirect; the existing session intent can resolve a former product slug only after rerunning exact SKU/publication/stock checks. These are bounded synthetic governance choices, not an approved real merchant redirect policy. D03 must be confirmed before use outside the fallback.

Storefront page metadata uses escaped title/description and locally resolved absolute canonical path, independent of tree positioning. Query-based filter/page/SKU views retain their canonical base and noindex/follow; receipt and safe error pages are noindex/nofollow. `/sitemap.xml` (GET/HEAD) uses the same public product, collection and visible tree selectors as browsing; canonical home and public directories plus current public records only. Exclude all former slugs, query strings, private/draft/archive pages, merchant/admin/auth/preview/health, cart intent/checkout and media. No cache across publication changes; deterministic bounded output (50,000 URL cap, fail safely with 503 if exceeded, not partial indexing). Production origin, crawl/index policy and large-catalogue sizing remain unapproved.

Fourteen `catalogue.test_public_discoverability` tests cover defaults/overrides/escaping, query canonicals, exact XML inventory and bound, safe not-found/receipt exclusions, audited stable identity and repeat rename, withdrawal/republish/archive, nested reparent and alias checks, collision/reuse/private targets/revision/confirm denial, role and direct mutation denial, DB alias constraint/protected deletion, current session SKU and media boundaries, and integrated reparent/canonical/sitemap/active-expired price checks. Expected 64 focused and 142 full tests at patch preparation. Actual execution is recorded below; final exact-commit and independent reviewer checks remain separate.

## Final implementation regression checkpoint (22 December 2026)

Actual `discoverability-validation-20261222-180759.log` (isolated project `fayis-p02-discoverability-20261222-180759`): Compose/build/PostgreSQL startup PASS; both additive migrations applied; Django check no issues, migration consistency no changes; 64/64 focused tests PASS in 29.074s, full 142/142 PostgreSQL regression PASS in 54.308s; disposable environment removed. The full run includes the accepted 78 P00/P01 tests and 64 P02 tests across `test_public_reads`, `test_public_browse`, `test_public_search`, `test_public_detail`, `test_public_pricing`, `test_public_discoverability`. Developer-supplied execution output inspected. This is the complete uncommitted application checkpoint, not execution of a final Git commit or actual remote CI.

Focused invocation: `docker compose -p <isolated-project> --profile test run --rm -T test python manage.py test catalogue.test_public_reads catalogue.test_public_browse catalogue.test_public_search catalogue.test_public_detail catalogue.test_public_pricing catalogue.test_public_discoverability --verbosity 2`. Full invocation: `docker compose -p <isolated-project> --profile test run --rm -T test`. Retain the earlier failure and successful rerun logs as historical evidence.

## Populated P01 upgrade

Driver `P02_10_populated_upgrade.ps1` (SHA-256 `ae34b65c0de0785c804a2fbc5349bcef43b4b30d08f829ffa07f5da6c6bd27ef`). Developer executed with Windows PowerShell, Docker Desktop 29.9.2 server readback, the pinned project Python/Django/PostgreSQL images and a unique Compose project `fayis-p02-upgrade-20261222-181737-39785a85`. The exact accepted P01 commit was exported with Git archive, built using a distinct image and migrated through 0004; the synthetic P00 seed and existing P01 owning services populated 4 products (2 published, 1 draft, 1 archived), 6 variants, 17 on-hand units, 3 ledger rows, a mixed committed/rejected CSV batch and revoked staff grant. Upgraded the same populated PostgreSQL database with the P02 candidate, applying 0005 and 0006; system check/no-change migration consistency PASS.

Actual `populated-upgrade-20261222-181737-39785a85.log` records equal rowsets and SHA-256 fingerprints across 17 legacy tables / 91 records. Original price/import exact retries, revoked grant, balances, private product/media denial, default metadata and sitemap readback pass. Existing proposed sale remains inactive; there are no generated aliases or scheduled windows. No comparison of auth password values or legitimate new schema/content-type/permission rows is implied. The disposable DB/container/network/volume were removed.

Original driver ended with a failing final PowerShell fingerprint extraction despite successful migration and identical emitted rowsets; mixed log encoding was suspected. Keep this failure in the untouched original log. The supplied console output was recomputed from canonical rowset JSON, and the developer separately normalized the original log in memory, compared and recomputed fingerprints and generated `populated-upgrade-20261222-181737-39785a85.evidence-verification.txt`. Supplemental check PASS; 17/17 tables and 91/91 records matched. Both before/after/recomputed digest:

`f7c1ac8166784b2f1080b5c6a481315fa0cbb1c926499243e62b1166619c620d`

Classify as developer-executed migration and supplemental integrity verification; do not claim the original script exited successfully or that production restore/RTO/RPO was proved. Retain P02-GAP-003 for log-wrapper hardening before reuse.

## Actual synthetic storefront demonstration

Driver `P02_11_storefront_demo.ps1` (SHA-256 `b18f3bc5d20babde962f1453020ec0e560dea4f9edb36570c0506f40983e85dd`). Actual isolated project `fayis-p02-demo-20261222-185036-9033e34d`, loopback port 8012, image manifest/ID `sha256:873224583d55ce464b0e9b9e1f5b137a73285d1b34e453e49bc0c012b1088197`, evidence `storefront-demo.log`. No real merchant data, no live credential, no external action. Start / Reparent / Expire executed via `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <driver> -Stage <stage>`.

| Observed state | Start | Reparent | Expire |
|---|---:|---:|---:|
| Published / private products | 17 / 2 | 17 / 2 | 17 / 2 |
| Variants | 21 | 21 | 21 |
| Stock units / ledger rows | 39 / 17 | 39 / 17 | 39 / 17 |
| Catalogue audit rows | 118 | 119 | 122 |
| Chairs parent | living-room | seating | seating |
| Sitemap canonical URLs | 28 | 27 | 27 |
| Selected SKU | CHAIR-ACTIVE | CHAIR-ACTIVE | CHAIR-ACTIVE |
| Regular INR | 2400.00 | 2400.00 | 2400.00 |
| Effective INR | 1800.00 | 1800.00 | 2400.00 |
| Active reduction | true | true | false |

All three stages report PASS, public HTTP readback PASS (home, two filtered pages, no match, exact SKU and intent denial, aliases, private product/media, sitemap), liveness/readiness/shop HTTP 200. Reparent uses `category.edit` and preserves product PK, category FK and canonical URL `/shop/products/synthetic-chair/`; the former `/shop/products/classic-chair/` redirects through the guarded alias. Living room drops from public tree when its last public branch moves. Expire explicitly withdraws, changes the authorized synthetic sale schedule to a past window and republishes; same SKU/stock retained, no sale display for expired offer. It is a schedule-change demonstration, not waiting for natural expiry. Exact clock boundary/start-inclusive/end-exclusive tests executed in the 142-test regression. Public browsing and intent readback do not mutate business rows. Actual demonstration is on the pre-commit candidate, not the final exact Git SHA or approved scripted browser runner. Demo Stop/readback not yet supplied at documentation preparation.

## Browser evidence inventory (reported 23 December 2026)

Developer reported 22/22 expected non-empty PNG files under the isolated demonstration's `ui/` directory. File names and sizes are **developer-reported inventory**; image contents, viewport, address bars, actual focus indicators and sensitive-data review have not been independently inspected. No inference of browser gate acceptance from file presence or the HTTP client tests. The approved P00 scripted browser runner remains unavailable (P02-GAP-001).

| Screenshot file | Bytes | Planned evidence |
|---|---:|---|
| `01-desktop-home.png` | 111236 | VA-006 desktop home |
| `02-mobile-home.png` | 137876 | VA-006 390px home |
| `03-mobile-category.png` | 139301 | VA-006 nested public category |
| `04-mobile-collection.png` | 121609 | VA-006 collection |
| `05-mobile-product-active-sale.png` | 97779 | VA-008/033 active selected SKU |
| `06-filtered-page-1.png` | 64919 | VA-007 filtered page one |
| `07-filtered-page-2.png` | 67551 | VA-007 persistent filters and second page |
| `08-mobile-no-results.png` | 61207 | VA-007 mobile empty state |
| `09-no-variant-selected.png` | 136239 | VA-008 no selected SKU |
| `10-regular-variant.png` | 127806 | VA-008/033 current regular SKU |
| `11-mobile-sold-out.png` | 73102 | VA-008/GC-02-01 sold-out selection |
| `12-cart-intent.png` | 104069 | VA-008 advisory session intent |
| `13-keyboard-focus.png` | 85579 | GC-02-01 desktop keyboard focus |
| `14-draft-direct-denied.png` | 58756 | VA-006/GC-02-01 draft URL denial |
| `15-private-media-denied.png` | 14422 | VA-006/GC-02-01 private media denial |
| `16-former-slug-redirect.png` | 137658 | VA-032 former public URL |
| `17-product-metadata.png` | 57363 | VA-032 product head/canonical |
| `18-category-metadata.png` | 54783 | VA-032 category head/canonical |
| `19-public-sitemap.png` | 183983 | VA-032 published-only sitemap |
| `20-category-reparented.png` | 86303 | GC-02-02 reparent and canonical stability |
| `21-sitemap-after-reparent.png` | 186451 | GC-02-02 updated sitemap |
| `22-expired-sale.png` | 125845 | VA-033/GC-02-02 same-SKU regular fallback |

Before publication inspect actual image content and redact or withhold any private information. Attach the original verified files and checksum manifest using an owner-approved independently accessible evidence location. Independent review of both contents and runner remains pending; do not mark reviewer/browser acceptance PASS based only on this inventory.

Final exact-commit validation and evidence packaging are still pending. Record actual final tested SHA, clean status, source diff, CI link/results, artifact locations and hashes in a separate post-commit handoff, not a self-referential SHA in the committed report.
