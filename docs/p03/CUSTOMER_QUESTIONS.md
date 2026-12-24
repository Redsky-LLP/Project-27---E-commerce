# P03 - Customer decision queue

P02 review identified no new customer questions. The following are existing
decision dependencies, not new customer scope. Actual merchant decisions
remain OPEN until the designated owner confirms an attributable record.
The supplied P02 review authorizes bounded P03 progression; no concrete
D04/D05 approval or authorized P03 fallback confirmation was supplied with
the entry artifacts. Preserve the P00 working restrictive fallbacks.

| Decision | Owner | Applicable gate | Required decision or authorized fallback |
|---|---|---|---|
| D04 | Merchant operations owner | VA-009/010/011, GC-03-01 | Confirm exact six-digit PIN, variant > product > category > store precedence, applicable category conflicts, explicit deny/no match, fee/ETA composition, mixed cart and pickup |
| D04 bulk | Merchant operations owner | VA-036 | Explicit separate go/no-go, role, template, preview/version/commit and conflict policy; withhold until approved; prove manual editor and absence of bulk mutation |
| D05 | Merchant owner and accountant | VA-012/013, GC-03-01, P04-P06 | Confirm fixed-point calculation, discounts, inclusive/exclusive tax, shipping, rounding, quote snapshots, fixture amounts and expiry/reconfirmation; no real statutory or live billing |
| D01 | Product lead and merchant owner | VA-010/036 | Preserve explicit scoped synthetic role boundaries, no inferred authority or new staff grants; actual merchant role policy open |
| D03 | Merchant catalogue owner and technical lead | VA-009/010/012 | Preserve published SKU, category hierarchy and visibility; real catalogue policy remains open |
| D07 | Merchant owner and platform lead | GC-03-01, P07 | Isolated Docker/PostgreSQL, no provider or hosting authorization |
| D06, D08, D09 | Respective owners | P04-P07 | Remain at their owning gates; no payment, messaging or installation workflow introduced |

## Proposed restricted fallback for approval (NOT YET APPROVED)

Suggested explicit synthetic policy, for confirmation on the applicable
phase post by the owner or authorized lead:

- Normalize exact six ASCII digits only; variant overrides product,
  then applicable category, then store. At selected precedence, deny/no
  match is blocked. Reject conflicting/ambiguous applicable category
  rules rather than guessing. No wildcard or inferred geolocation.
- Manual editor only, synthetic merchant owner authority; no automatic
  staff delivery grant. Keep pickup and bulk import withheld unless
  separately authorized. Show denied and mixed-cart affected lines,
  with no payable/reservable result for unsupported cart.
- Specify explicit test-only delivery fee and ETA in each allowed rule.
  Proposed examples for approval: INR 0 and 2 days for an inclusive
  INR 2400 fixture; a separate INR 100 and 3 days case for charge proof.
  Proposed fee composition: charge the agreed single cart delivery fee
  once when all effective line terms agree; otherwise block as ambiguous.
  Values are synthetic demonstration terms, not service promises.
- Use a single fixed-point INR calculation, the accepted active-sale
  price expression and exact two-decimal arithmetic. INR 2400 inclusive
  plus zero fixture delivery fee stays INR 2400 payable in the quote;
  no invented tax addition, rate, HSN or real billing claim. Document
  agreed synthetic discount/tax/delivery breakdown and version/expiry.
  Proposed fixtures are for approval, not live policy.
- Reserve only a current, validated and explicitly confirmed quote, with
  deterministic quantity checks, bounded technical expiry and retry.
  Record the chosen synthetic quote/hold lifetimes and revision behavior
  before execution; no consuming an order or payment in P03.

Record exact owner/lead decision text or reference, date, identity, scope
and any remaining limitations here before the applicable dependent work.
The fallback does not close D04/D05 for real merchant operations.

## Completion-candidate disposition (24 December 2026)

No new customer scope is requested. The developer exercised the restricted
synthetic behavior only: exact rule precedence with multiple category
matches blocked; one shared rule ID/revision for an illustrative cart fee
and ETA, not just equal nominal terms; explicit rule terms, inclusive
fixed-point INR with zero additional fixture tax, ten-minute quote
and five-minute hold capped by quote deadline. These are technical test
choices, not signed commercial policy. The synthetic amounts INR 1900
and INR 2500 are the same one-unit product with INR 100 fixture delivery
before/after schedule correction. The INR 2400 no-charge fixture is tested.

D04 delivery/pickup/bulk and D05 calculation remain OPEN; no independent
owner approval URL or exact fallback decision is available. Withhold
pickup and bulk; automated manual create/edit/history, replay and denied
role routes passed, and manual editor screenshot filenames reported.
Do not infer decision closure, commercial fee composition, tax rate,
HSN, actual SLA, production hold retention/scheduler, order submission,
or release approval. Before dependent P03 acceptance / P04-P06
activation, obtain the applicable owner disposition on the approved
phase post or an explicitly approved restrictive fallback. Carry
D01/D03/D07 and remaining decisions to their owning gates.
