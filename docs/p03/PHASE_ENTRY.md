# P03 - Phase entry assessment

Date: 23 December 2026. Disposition: **AS WRITTEN**. Entry artifact checks
complete; dependent policy implementation remains conditional on recorded
D04/D05 approval or an authorized restricted synthetic fallback.

## Authority and baseline

- Phase scope: Delivery, cart pricing and reservation; BR-009, BR-010,
  BR-011, BR-012, BR-013 and conditional BR-036. Integrated GC-03-01.
- P02 reviewer text supplied by developer: PASS WITH ACCEPTED LIMITATIONS;
  P02 accepted for bounded progression; APPROVED - PROCEED WITH P03.
  The reviewer independently confirmed exact P02 source and 142/142
  PostgreSQL CI tests. Browser, evidence and governance qualifications remain.
- Application repository: https://github.com/Redsky-LLP/Project-27---E-commerce
- Accepted predecessor: `2036b175824db2895ae0f97c6d337f85ed39f748`,
  branch `p02/storefront-browsing`.
- P01 predecessor: `0011d05d257b635ad249540b7b18f155142d09fc`.
- Reconciliation/main baseline as reported at P02 handoff:
  `a909133671086698d20d29e403c7d5e911a2c22b`.
- P03 branch: `p03/delivery-cart-reservation`; developer output shows creation
  from the exact accepted SHA, matching fetched remote P02, clean tree.
- Accepted P02 CI job:
  https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/51143264490/job/157944271133
- Approved instructions repository URL/SHA, exact attributable approval post
  and owner/reviewer identities: OUTSTANDING (P00-GAP-001/007). No claim of
  independent retrieval of those records.
- Evidence repository/location: approval/access reconciliation outstanding.
  P02 reviewer explicitly requested separate application and accessible
  review evidence locations; retain original P00/P01/P02 packs and hashes.
  No new repository, public sharing or merge authorized by this document.
- Final P03 tested SHA and CI: NOT_RUN.

## Governing inputs and fresh entry evidence

Read supplied Sets 01-04 v1.0.2: Product Bible, traceability and D01-D09,
P03_IMPLEMENTATION_FEEDER.md, domain/business rules, UI journeys and
reference contract, data/API contracts, engineering/security/developer
guardrails, execution, validation and closure standards. Rechecked all
57 internal checksum entries (11/17/5/24; no mismatches). Archive checks
do not replace approved instructions Git provenance.

| Artifact | Identity |
|---|---|
| Fresh code-only snapshot | repomix-p03-entry-2036b175824d.json (Repomix 1.18.1) |
| Repomix SHA-256 | `7571fab0b888ea5e986d0a14463ad9d6463a83e248c882b1043eb1d9d3f4614c` |
| Entry manifest SHA-256 | `c752ba802a744464449e55661465dfecf2768fa4838cde62aaa3f3a97e86ca0c` |
| Tracked inventory SHA-256 | `d00646d62e902ee88b4c4245082fa8fb9e3bfd8ae5decc915daec80fbfd350b2` |
| Accepted-source archive SHA-256 | `ce1341d2eab77346874b190bfbb3b635d8b72888e806b4840370360d092ee33b` |
| Selected text paths | 102/102, 100% selected path coverage; 0 missing/unexpected |
| Complete inventory | 129 tracked files; 27 documented text-snapshot exclusions |
| Secret scans | Developer-reported Gitleaks PASS for history, exact tracked source and generated entry snapshot |

Assistant-side checks of uploaded artifacts: all four file hashes match
the supplied output or manifest; ZIP integrity and commit comment checked.
All 129 file paths, byte counts, SHA-256 values and computed Git blob IDs
match the inventory. Repomix path set equals the manifest selection and
all 102 text contents match the archive after UTF-8 BOM, line-ending and
outer-whitespace normalization (raw text differs for 92 files; normalized
content differences 0). Entry Repomix SHA equals the reported P02 final
Repomix SHA. The 27 excluded files are present in the full exact archive,
including governance docs and two binary media assets. Relevant omitted
documents were inspected directly. These are artifact-consistency checks
and source inspection, not independent retrieval of the remote Git commit
or formal independent reviewer acceptance. The archive contains source,
not applied database state. Entry coverage is not test coverage.

## Six-axis assessment (0-2)

| Axis | Score | Basis |
|---|---:|---|
| Domain | 2 | Scoped delivery, current SKU pricing, cart quotes and stock lifecycle |
| Change surface | 2 | Additive models/migrations, read/write services, merchant and public routes/templates and tests |
| Data/integrations | 2 | Actual PostgreSQL policy, session cart, quote and reservation state; no external provider |
| Dependency/recovery risk | 2 | Concurrent holds, negative adjustment, stale pricing/policy, safe retry, populated upgrade and P00-P02 preservation |
| Role/workflow breadth | 2 | Guest/session isolation, owner policy control, denied/revoked staff paths and scoped line outcomes |
| Validation burden | 2 | Six VA cases (one conditional), GC-03-01, two DB sessions, expiry replay, browser and complete regression |
| Total | **12/12** | AS WRITTEN |

Use local incremental checkpoints in the prescribed feeder sequence.
They are not a split, rescheduling or acceptance reduction. Do not alter
phase scope absent Product Owner approval on the governing phase post.

## Source-first dependencies and planned change surface

- Delivery policy: `catalogue/models.py` has a single product category FK,
  category hierarchy, single-store variants, and no current delivery rule
  tables. `accounts/models.py` and `accounts/services.py` enforce an explicit
  grant vocabulary; none is a delivery-policy grant. Policy commands need
  a server-derived active owner/authorized role and store, with version,
  idempotency and audit; do not infer delivery rights from catalogue or stock
  grants. New delivery services/forms/views/templates/tests and additive
  migrations should be restricted to approved scope. Keep manual editing
  and deny any unapproved bulk route. Policy details in CUSTOMER_QUESTIONS.
- Public eligibility: `catalogue/public_reads.py`, `public_views.py`,
  `public_urls.py`, `public_detail.py` and storefront product template
  provide published, sellable, exact-selected-SKU reads. Share one delivery
  evaluator between product advisory check and the authoritative cart.
  Revalidate publication, scope and rule revision; reject malformed or
  unmatched PIN, explicit deny, ambiguous applicable rules, wrong SKU.
  Preserve existing slug/media/sitemap protection and merchant access.
- Cart: `public_detail.py` stores a one-unit `p02_cart_intent` session value
  (product slug, SKU, quantity); `public_views.py` validates current public
  selection and on-hand. No current durable cart, quote or reservation.
  Implement authoritative session-bound quantities, server cart/version,
  per-line delivery results, method and explicit quote confirmation through
  owning service. Keep accepted advisory route compatibility or trace any
  required owning-phase change and regression. Never accept client prices,
  store/owner identities, or stock outcomes. Reject CSRF/direct/foreign
  cart inputs; do not introduce an order or payment endpoint.
- Pricing: `catalogue/public_pricing.py::with_display_prices` owns the
  time-aware INR effective price expression, regular fallback and valid
  scheduled sale window [start, end). `Variant` has `price_revision`,
  regular/sale fixed-point amounts and DB checks. Build server-owned quotes
  from the same effective-price rule at one aware instant; persist line
  quantity, regular/effective price, policy versions, component values,
  currency, version/expiry and server total. Reprice all changed contexts
  and require explicit reconfirmation; use the approved synthetic inclusive
  INR 2400 example only with recorded fallback, no statutory tax claim.
- Stock: `catalogue/stock_services.py::_locked_variant/_post` uses
  membership -> store -> variant row locks, audited unique operation,
  revision and bounded on_hand; `services.py` and `import_services.py`
  also lock store before mutations. Active holds do not yet exist.
  Add versioned durable holds with session/cart binding and quantity;
  deterministic variant locking compatible with accepted lock order.
  Protect active commitments in negative adjustment, expiry and all
  existing stock write paths. Reservation/release/expiry must change
  reserved availability exactly once without altering physical on-hand
  for unconsumed holds. Record terminal state and audit; no P04 consume/
  order/payment activation. Protect from duplicate requests, contention,
  changed quote and invalid state. Reconcile on_hand, reserved, available
  and ledger after concurrent and repeated requests.
- All current availability surfaces need coordinated review: `public_detail.py`,
  `public_views.py`, `public_browse.py`, `public_filters.py`,
  storefront product/cart_intent templates, `stock_views.py` and merchant
  stock index/history/adjust templates. Existing views display on_hand or
  hardcode zero reserved; use shared held/available reads after holds exist.
  Do not silently reduce ledger-backed physical on_hand to simulate a hold.
- Existing Django/PostgreSQL Docker and CI already execute migrations,
  DB grants, seed replay, complete tests and health/negative smoke. Prefer
  additive migrations in existing catalogue/accounts apps; no unnecessary
  dependency, build, CI, or framework change. Prove populated P02 upgrade,
  preserve P00-P02 behavior and inspect exact outgoing diff. Planned source
  families are not a claim that files have been changed.

## Implementation and acceptance sequence

| Requirement / validation | Planned observable proof |
|---|---|
| BR-010 / VA-010 | Manual exact six-digit rule editing; variant/product/category/store precedence; explicit allow override/deny, malformed/no match or ambiguity blocked; role and version/retry tests |
| BR-009 / VA-009 | Product detail selected SKU PIN check; allowed/denied outcomes agree with authoritative cart after revalidation |
| BR-011 / VA-011 | All cart lines checked under effective policy; affected lines, charge/ETA, independently permitted pickup only; unapproved pickup absent/denied |
| BR-012 / VA-012 | Current effective regular/sale price, quantitative server quote and exact component totals; forged client money ignored/rejected; stale price/policy/expiry explicitly requoted and accepted; inclusive example |
| BR-013 / VA-013 | PostgreSQL synchronized independent sessions competing for one unit, exactly one hold, rejected loser, no negative availability; repeated expiry/release once; stock adjustment cannot break a commitment |
| BR-036 / VA-036 | Withhold until explicit D04 bulk approval; prove manual editor works and bulk routes cannot mutate; conditional NOT_APPLICABLE only after proof. If approved, separate preview/commit/version/audit and conflict/replay evidence |
| GC-03-01 | Integrated exact allowed/denied/override/missing/mixed cart/pickup boundary, concurrent final-unit and replay persistence checks against actual owning services |

All P03 runtime acceptance rows are NOT_RUN. Applicable D04/D05 decisions
are OPEN pending owner/lead-confirmed policy or documented restricted
fallback. The P02 progression decision authorizes entry; it does not by
itself establish the missing concrete merchant policy. Unaffected source
assessment and documentation may proceed; do not enable dependent rule,
quote or hold behaviors outside the authorized fallback. See customer queue
for required approval and separate consolidated gap register for technical
and provenance limits.

## UI reference firewall and exclusions

Apply ADAPT only to generic mobile product, PIN, cart and status patterns
in the approved screen contract. Preserve original brand and layouts,
accessibility and keyboard labels; show selected SKU, safe per-line reasons,
stale quote prompt, exact server total, and stock denial without internal
IDs. Capture actual tested 390px and desktop browser states, including
keyboard and errors. No evidence from simulated HTML is a runtime result.
Record reference-led deviations separately; no new reference-led features.

No payment execution, order creation, authoritative P04 checkout submission,
provider/carrier calls, real merchant/customer data, commercial activation,
production deployment, or unauthorized publication. Retain all inherited
P00-P02 gaps and accepted source. No P03 release or phase acceptance asserted.

## P03_04 - Bounded progression clarification

Developer reiterated the supplied reviewer's explicit P03 progression
authorization. No repeat phase approval is requested. This checkpoint
implements the unaffected manual rule infrastructure and exact synthetic
rule evaluator, without treating this as signed D04/D05 business policy.

The conservative interpretation follows the stated scope precedence and
rejects ambiguous applicable category rules (including multiple ancestor
matches). Rule fee and ETA must be explicitly entered for each synthetic
allow rule, with no defaults, no seeded merchant coverage and no fee
composition decision. Deny clears terms. Only the active synthetic owner
can manage rules; existing catalogue and stock staff grants convey no
delivery permission. Scope/target/PIN identity stays immutable; revisioned
edits and identical replay are supported. Category references protect
existing identity from deletion. Technical bounds: exact six ASCII digits
after surrounding whitespace trim, INR 0 to 999999.99 in two decimal
places, and ETA 0 to 365 days; these are input bounds, not approved live
delivery policy. The evaluator returns a prospective per-variant result,
not stock reservation or checkout authority. Pickup and bulk paths remain
absent. Actual D04/D05 owner dispositions and mixed-cart/quote policy
approval remain at their applicable gates. The rule tests use explicit
synthetic terms solely as fixtures.

## P03_06 - Cart-only restricted preview

Preserve accepted P02 advisory route for regression, but replace its
product action with the actual session-bound cart. Use the existing
synthetic store lock before cart mutations or consistent current reads;
no hold, physical stock adjustment, checkout or payable quote. No
unapproved pickup, bulk import, tax calculation or actual commercial
delivery rules. To avoid assuming fee composition, show an illustrative
cart fee/ETA only when every line resolves to the same exact effective
rule revision; otherwise show affected lines and block the combination.
Actual D04/D05 decisions are still open. Technical cart bounds and
session binding are described in validation evidence; no owner approval
of live policy is inferred from the phase progression decision.

## P03_07 - Restricted versioned quote

Use the documented inclusive INR 2400 arithmetic example; no additional
tax in the fixture, no actual statutory rate or tax breakdown. Reuse
current effective price, per-line delivery and the P03_06 same-rule
composition restriction. Ten-minute technical quote lifetime is chosen
for deterministic synthetic tests, not commercial policy. Server quote
version, component snapshot, payload-bound retry receipt and explicit
confirmation are added before reservation; stale, ineligible or expired
quotes cannot authorize holds. Actual D04/D05 scope decisions remain
open, no real payment, order or checkout authority.

## P03_08 - Reservation-only scope

Implement committed synthetic holds with separate reserved balances and
versioned commitment movements, no physical stock consumption or order
creation. Technical hold lifetime five minutes capped at the quote expiry.
Store lock then ascending variant IDs; active cart has one hold and is
read-only until release/expiry. Expiry is an internal bounded management
command and replay-safe terminal transition, not an activated scheduler;
overdue holds remain protected until processed. All current availability
reads and stock adjustments respect reserved commitments. D04/D05
merchant policy and operational retention/scheduling decisions remain
open; preserve the restricted fixture and earlier accepted limitations.

## P03_11 - Developer implementation checkpoint (24 December 2026)

Original entry disposition and six-axis assessment remain AS WRITTEN
12/12. Later developer transcripts report 67/67 focused and 209/209
full PostgreSQL PASS; populated accepted P02 migration preserved 18
legacy tables / 98 selected records; Start/Reprice/VerifyHold/Expire/
Verify and 23/23 screenshot inventory reported. Historical NOT_RUN
statements above are entry/patch-preparation assessments, not current
runtime results. See VALIDATION_EVIDENCE and P03_COMPLETION_REPORT for
precise evidence classifications.

No approval of the proposed D04/D05 fallback has been independently
retrieved. Only the restricted synthetic implementation/demonstration
was exercised under the supplied bounded progression instruction.
No phase expansion, payment, order, pickup, bulk PIN import or live
activation. D04/D05 and inherited decisions stay open at their owning
gates; record owner disposition before any dependent acceptance/use
requiring that policy. The final tested SHA, CI, independent browser
and artifact inspection, formally approved instructions provenance and
phase acceptance remain pending. Preserve all original evidence.
