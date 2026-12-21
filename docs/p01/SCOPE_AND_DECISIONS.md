# P01 implementation scope and decision boundaries

## Authority and provenance

P00 technical acceptance and bounded P01 progression were communicated by
the reviewer. The developer confirms progression approval. Preserve the
accepted technical predecessor 14e174a8a731e456e355d2a8ec9430087cd51ab9
and its subsequent documentation-only revision
a909133671086698d20d29e403c7d5e911a2c22b.

Sets 01-04 v1.0.2 and the P01 feeder were inspected. The supplied archives
passed their listed checksums; those checksums are not an approved instructions
Git SHA. Attributable approval/decision links and independent evidence review
remain pending where documented. See PHASE_ENTRY.md, GAP_REGISTER.csv,
CUSTOMER_QUESTIONS.md and the historical P00 records.

Execution disposition: AS WRITTEN; phase-entry six-axis score 12/12.
No phase split, resequencing, new integration, or expansion of requirements
is claimed. The following technical design limits implement the restricted
synthetic fallback; they do not settle real merchant decisions.

## D01 synthetic role boundaries

- Single synthetic merchant store (database constraint on store identity).
- Django authentication and session/CSRF protections; no public registration,
  admin bypass, real accounts, or automatic catalogue/stock grants.
- Membership must be active; each permission is explicit and independently
  checked server-side. Owner role permits scoped staff grant/revoke, not an
  implicit bypass of catalogue or stock action grants.
- Catalogue read/edit, price, publication, import, category management,
  stock read and stock adjustment are separate capabilities. Mutations
  recheck grants under locking; revisions and operation IDs protect retries.
- No refund or customer-export permission or implemented route; no financial
  or customer workflow introduced. Role changes produce actor/target audit.

## D03 synthetic catalogue/import/category boundaries

- Stable category/collection/product slugs; configurable tree with cycle,
  depth and node limits; protected deletion preserves references.
- Text, integer, decimal-string and boolean attributes with configured codes
  and bounded validation. Product/variant records are independent of
  furniture or apparel types.
- Normalized uppercase ASCII SKU, unique per store. Priced or stocked SKUs
  keep their identity. Publication requires draft state, valid priced
  variants, category, description and ready allowlisted media. Withdraw
  and archive produce audited state changes. No shopper availability claim.
- Fixed synthetic CSV mapping:
  product_slug,sku,label,attributes,regular_price,sale_price,stock_quantity.
  UTF-8, up to 500 physical data rows and 256 KiB; no multiline fields,
  implicit update, or real-data import authorization. Create into existing
  draft products only; reject all ambiguous normalized duplicate occurrences.
  Preserve per-row issues. Preview writes only staging records; explicitly
  confirmed commit binds actor/store/mapping/file hash/revision/operation ID
  and rechecks grants and current data; valid rows use owning catalogue
  and stock services in per-row savepoints. A denied batch cannot partially
  commit. Exact retry returns original outcome. A new duplicate file retains
  existing data.
- Variant balance and separate revision; integer quantity bounded 0-1,000,000;
  nonzero adjustment and reason mandatory; store and row locks, unique
  operational reference and atomic ledger/balance update. Opening stock
  bound to its actual import row and newly created variant. Archived stock
  read-only; no active holds/reservations. Available equals on-hand only
  in this phase. No unauthorized changes to stock.
- These limits are conservative implementation choices for synthetic review,
  not approved commercial file mappings, catalogue sizes or service levels.
  1,000 products/5,000 variants/20 sessions are unqualified measurement
  hypotheses; no throughput or portability claim.

## Other decision boundaries

D05: fixed-point synthetic INR price; proposed sale price must be positive
and lower than regular. Sale activation, tax/rounding policy, quoting,
invoicing, payments and refunds are not implemented or approved here.

D07: use the pinned existing local Docker/PostgreSQL stack and two original,
allowlisted synthetic PNG fixtures served only to a permitted merchant.
No production media storage/upload capability or deployment claim.

No cart reservation, public storefront journey, checkout, payment,
fulfilment, customer export, live data, or commercial activation is authorized.

## Reference firewall

The supplied reference register classifies generic merchant list/table,
variant and category task patterns as ADAPT. Retain original restrained
merchant styling and synthetic illustrations; no external proprietary
interface or assets copied. Reject unrelated order/analytics/customer,
draft-order, checkout and storefront concepts in this phase. The supplied
HTML demonstration is not runtime evidence. Actual browser views and source
are the review evidence. Basic merchant entry/roles styling and optional
search/filter polish are recorded for reviewer classification, not treated
as authority for extra functionality. No reference-led schema, API,
authorization, workflow or phase expansion is proposed.
