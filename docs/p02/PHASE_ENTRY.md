# P02 - Phase entry assessment

Date: 22 December 2026. Execution disposition: **AS WRITTEN**.

## Authority and source linkage

- Scope: Storefront browsing and product details (BR-006, BR-007, BR-008, BR-032, BR-033; preserve BR-031 from P01).
- Governing P02 post and P01 engineering review text supplied by developer. Reviewer disposition: P01 PASS WITH ACCEPTED LIMITATIONS; CLOSED FOR BOUNDED PROGRESSION; authorized unaffected P02 work within synthetic fallback. The exact attributable post link, Product Owner identity and approved instructions repository URL/Git SHA remain outstanding under the P00 governance gaps. This does not establish unrestricted merge, live merchant or release authority.
- Application repository: https://github.com/Redsky-LLP/Project-27---E-commerce
- Accepted starting commit: `0011d05d257b635ad249540b7b18f155142d09fc`, branch `p01/catalogue-roles-stock`.
- Accepted predecessor reconciliation: `a909133671086698d20d29e403c7d5e911a2c22b` (remote main unchanged in developer readback).
- P02 branch: `p02/storefront-browsing`, created from the exact accepted commit; developer reported clean working tree before edits.
- P01 CI run: https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/50860116101 ; reviewer independently confirmed 78/78 PostgreSQL tests, including the refund/export negative paths. P01 browser/Repomix evidence access remained outstanding through reviewer mechanism. Existing artifacts are retained, not regenerated as P01 evidence.
- Final P02 tested commit and actual CI: NOT_RUN at entry; bind after validation.

## Governing inputs and fresh entry source

Sets 01-04 v1.0.2 supplied archives (57 internally listed file hashes previously checked), Product Bible, traceability, decisions, P02_IMPLEMENTATION_FEEDER.md, UI and user journey guide, data/API contracts, UI reference/design contract, engineering and code/data security guardrails, developer working rules, execution and validation/closure procedures read. Archive checksums do not substitute for an approved instructions Git SHA.

| Artifact | Value |
|---|---|
| Fresh Repomix | `repomix-p02-entry-0011d05d257b.json`, v1.18.1 |
| Repomix SHA-256 | `eb501be69adb8cf90201817eb5607f469644dbe653271969a2d4e4810c4d6842` |
| Manifest SHA-256 | `72732328e7ba55b3bd2ab7bae943a82d938555d6cd37bce61e29af4d24715246` |
| Tracked inventory SHA-256 | `9d15ded71fc599854889beaa975a5ca62b50035105d8088121e03bb89b2f24c5` |
| Accepted-source archive SHA-256 | `a3f3bb272a0c85d3628e5fa9f17a852c024b6b94ef37b417748e5ffce3747d65` |
| Selected path coverage | 73/73 = 100%; missing 0, unexpected 0; not test coverage |
| Full inventory | 94 Git blobs; 21 documented exclusions from text snapshot (project docs, marker, two binary PNGs) |
| Security | Developer-executed Gitleaks history, archived tracked source and snapshot scans PASS; no detected leaks, not a guarantee of safety |

Artifact checks during preparation: all four uploaded hashes match the supplied execution output or manifest. ZIP commit comment matches accepted SHA. The 94 members exactly match the inventory with matching byte lengths, SHA-256 hashes and computed Git blob IDs. Repomix file keys equal the scoped selection; selected text matches archive after UTF-8 BOM/newline/outer-whitespace normalization. Exclusions are all present in the exact archive; inspected relevant governance docs, media adapter, PNG inventory and source. This is artifact-consistency verification, not an independent fetch of the remote Git commit or independent reviewer closure of P01-GAP-001/002.

## Six-axis assessment (0-2)

| Axis | Score | Basis |
|---|---:|---|
| Domain | 2 | Public navigation, search, product detail, publication, stock and offer semantics |
| Change surface | 2 | Shared catalogue selectors, public routes/templates, metadata, focused migrations and tests |
| Data/integrations | 2 | Actual PostgreSQL catalogue/variant/price/media and bounded queries; no new external service |
| Dependency/recovery risk | 2 | Preserve accepted merchant and P00 routes, non-destructive migrations, stable slugs, sale expiry and publication withdrawal |
| Role/workflow breadth | 2 | Guest versus owner/staff boundaries; direct URL/media/intent bypass checks |
| Validation burden | 2 | Five VA, two integrated gates, responsive desktop/390px, keyboard and negative paths |
| Total | 12/12 | AS WRITTEN |

Implementation checkpoints are local validation increments within the same phase, not a phase split or acceptance change. No scope expansion or reordering is proposed. Any material change requires approval on the governing post.

## Source-first findings and affected paths

- `accounts/models.py`: single-store check constraint (id=1); owner/staff grants unchanged. `catalogue/services.py`, `catalogue/forms.py` and catalogue models: P01 publish/withdraw/archive atomically update product state and variant sellability; publication requires category, priced variants, ready allowlisted images. Preserve all mutation/grant paths. Draft/archived records must never enter public selectors. Existing merchant media URL is authenticated and requires catalogue.view; do not expose it to shoppers even when they are merchant-authenticated.
- `catalogue/models.py`: category parent relationships and stable immutable slugs; no category publication flag. Public navigation should derive visible branches from published product associations and their ancestors, not expose unused/draft-only paths. P01 product/category slugs are not currently editable; retain identity on reparenting. D03 remains unresolved for real slug edits and redirect governance. Review approved synthetic alias/redirect behavior at VA-032; do not invent a real merchant redirect or open redirect.
- P01 variant regular and proposed sale prices use fixed-point INR with DB constraints; sale activation and dates absent. At BR-033 add only the owning-phase effective-sale inputs/validation and preserve regular-price fallback; no existing proposed sale becomes active by default. D05 fiscal/quote/order parity remains a later gate; no tax/payment logic. P01 balance has no holds, so only on_hand is observable; sold-out variants remain visible but cannot produce a valid SKU intent. P03 owns authoritative stock reservation/checkout validation.
- `catalogue/media.py` permits two original synthetic PNG keys; no raw file paths, general upload, external storage or private storage publication. Recheck publication and ready status each request; no public caching across withdrawal. Media key alone is not authorization. P00 `preview` and health routes remain unchanged; `config/urls.py` adds a distinct `/shop/` storefront family to preserve the P00 `/` seed readback contract. Stable human-readable product/category paths must not depend on tree position. No storefront is deployed to the public internet.
- Existing pinned Docker image already copies catalogue; no new framework, dependency or build change needed for the initial read foundation. Source targets: `catalogue/public_reads.py`, `public_views.py`, `public_urls.py`, `test_public_reads.py`, `config/urls.py`; then storefront templates and tests, bounded queries/filter handling, nested category/collection navigation, metadata/sitemap and additive fields/alias and pricing tests only as required by the approved phase. Exact later changes will be inspected before applying; no P01 migration rewritten.

## Required acceptance and scope trace

| Requirement | Validation | Planned actual proof |
|---|---|---|
| BR-006 | VA-006 | Responsive configured synthetic home/category/collection navigation; published-only list and direct slug/media requests |
| BR-007 | VA-007 | Bounded query, price/availability filters, deterministic ties and persistent paging/no results |
| BR-008 | VA-008 | Actual variant price/SKU, stock, media, specs/warranty when configured; select exact available SKU for cart intent only, deny missing/sold out/draft |
| BR-032 | VA-032 | Readable stable canonical URLs, title/description, approved safe alias redirect, published-only sitemap |
| BR-033 | VA-033 | Regular price fallback, active valid lower offer, expired/invalid offer, selected SKU; P03/P04 quote/order parity remains later |
| BR-006/007/008 | GC-02-01 | Actual 390px/desktop/keyboard, draft direct/media denial, no-results and sold-out, actual diff/reference audit |
| BR-031/032/033 | GC-02-02 | Reparent category through owning service, public tree and canonical link stability, sitemap exclusions, active/expired sale simulation |

All P02 acceptance rows NOT_RUN at entry. First checkpoint exercises read predicates and HTTP media boundaries only; does not establish complete VA-006, VA-008, GC-02-01, or any other full phase acceptance. Browser runner remains open, capture actual tested browser evidence, not the simulation HTML. No authoritative checkout, PIN, reservation, payment, customer deployment, refund/export or commercial use.

## UI reference firewall

Set 02 07_UI_REFERENCE_AND_DESIGN_CONTRACT: ADAPT generic mobile category/collection, variant and cart task patterns using original branding, layouts and assets; do not copy proprietary interface/artwork. ADAPT approved task/accessible component patterns only; REJECT draft order, unrelated merchant screens and out-of-phase commerce expansion. The first read checkpoint has no new page presentation; existing two synthetic PNGs reused only. Subsequent storefront UI must demonstrate 390px/desktop, keyboard, no-match, stock/selection and safe errors with actual tested screenshots. Review diffs against approved source/role/screen contracts; optional improvements go to gap register, not schema or authorization changes. See GAP_REGISTER.csv and CUSTOMER_QUESTIONS.md.
