# P02 scope and decision firewall

Prepared 23 December 2026. Bounded progression from accepted P01
`0011d05d257b635ad249540b7b18f155142d09fc`, reviewer disposition PASS WITH
ACCEPTED LIMITATIONS supplied by developer. AS WRITTEN, six-axis entry score
12/12. No phase split, reordered scope or production/merge approval.

## In-scope implementation

| Requirement | Owning code | Bounded approach |
|---|---|---|
| BR-006 | catalogue/public_reads.py, public_browse.py, public_views.py, public_urls.py, templates/storefront | Synthetic configured home/store name; categories are visible ancestors of published products; collections require published associations; published-only guest detail/media, separate from merchant access. |
| BR-007 | catalogue/public_filters.py, public_browse.py, public_views.py | Allowlisted bounded query, exact display starting-price filters, stock presence, stable deterministic name/price ties, page size 12 and validated pager query persistence. No arbitrary store/page-size, invalid input cannot widen results. |
| BR-008 | catalogue/public_detail.py, public_views.py, templates/storefront/product.html and cart_intent.html | Explicit exact SKU selection, price/stock, product and selected-variant specifications and configured warranty; CSRF-protected one-unit session intent; deny missing/forged/out-of-stock or private SKU, no stock change/reservation. |
| BR-032 | catalogue/public_discoverability.py, models.py, services.py, forms.py, migration 0006 | Editable optional metadata with catalogue defaults; stable root slug canonical independent of tree; controlled owner-confirmed former public slug tied to record FK; no external target, alias reuse or unpublished redirect; local 302/no cache, current canonical-only sitemap with 50,000 URL bound. |
| BR-033 | catalogue/public_pricing.py, services.py, forms.py, models.py, migration 0005 | Explicit valid lower INR sale and complete aware time window; start inclusive, end exclusive, fallback regular; consistent selected SKU/card/filter/intent readback. Existing proposed prices inactive. |

## Authorization and data changes

- Preserve P01 explicit store/grant, audit, revision, operation-ID and lock
  contracts. Existing standard catalogue edit forms do not allow slug or
  sale-window input; prior price payload fingerprints and replay are preserved.
  P02 adds separate authorized draft product metadata and sale schedule
  commands, category metadata command and owner-confirmed public slug change
  commands requiring their existing applicable grants. Alias targets are
  protected references; old slugs stay reserved against collision/reassignment.
  Product/variant/category identity, stock ledger and import history are
  retained. No new staff grant or implicit permission.
- Two additive migrations remove no existing P01 fields. Existing sale window
  values are null and metadata overrides blank on upgrade. No data rewrite or
  auto-generated alias. Populated P01 upgrade fingerprint proof is separate
  from fresh migration/regression.
- Guest store is the existing synthetic store only. All public product
  association, ready allowlisted image, category, SKU and sitemap selectors
  recheck current publication status. Private merchant media URL remains
  authenticated and grant-scoped. Query pages are noindex/follow; error and
  selection receipts omit discoverability metadata/noindex.
- Existing P00 seed/health/preview routes and six tests are preserved. No
  new dependency, framework, database role, external integration, deployment
  adapter, Dockerfile or Compose change. Existing CI definition retained.

## Reference decisions and UI/UX guardrails

ADAPT generic mobile category/collection navigation, readable card/details
and SKU selection patterns, keyboard focus/skip controls, responsive
form/pager layouts and empty/denied states from the approved screen scope.
Use original merchant-name presentation and the two existing synthetic image
fixtures. Do not reproduce a proprietary interface/artwork or treat the
supplied design simulation as actual runtime evidence. REJECT unapproved
commerce, optional merchant screens, customer data and commercial workflow
changes motivated by visual references. Actual source-path difference
inspection found changes in catalogue, config/urls.py, the preview navigation
link and P02 documentation only before completion documentation; no observed
reference-led changes to out-of-phase services. Full visual interpretation
and exact final diff remain for reviewer inspection; see P02-GAP-001.

## Decisions and exclusions

D01/D03/D05/D07 unresolved for non-synthetic behavior; owner/reviewer must
confirm merchant roles, publication, warranty, alternate/old slug and SEO
policy, pricing/quote parity, production storage/hosting/scale. Decisions
listed in CUSTOMER_QUESTIONS.md. The explicit synthetic alias state and
temporary no-cache local redirect are not production URL policy approval.
D05 later authoritative price parity and fiscal decisions are P03/P04;
no holds, quote, checkout, payment, refund or customer export. D07 load,
restore, media-provider, RTO/RPO and deployment qualification are later gates;
this local migration upgrade is not full production recovery qualification.
No production merchant or customer activation. P02 cart intent is session
selection only, not a commercial order or stock promise.

P01 gaps and governance records retained with reviewer-provided P01 closure
disposition; no independent P02 acceptance or P03 authorization is claimed.
The current approved phase remains authoritative; neither UI references nor
reviewer improvement suggestions authorize changes to the architecture, code
contracts or future phase placement.
