# P03 - Source-grounded completion candidate

Prepared 24 December 2026 using the supplied Set 04 v1.0.2
source-grounded review and dual-repository templates (v1.3.6).
Provisional developer handoff, not the unavailable official 98
completion format, independent acceptance, production release or
authorization to proceed to P04.

## Review identity

| Field | Actual value |
|---|---|
| Project / phase | Fayis E-commerce / P03 - Delivery, cart pricing and reservation |
| Governing instructions | Supplied Sets 01-04 v1.0.2 and P03_IMPLEMENTATION_FEEDER.md; archive checksum checks recorded in PHASE_ENTRY.md |
| Instructions repo / approved SHA / exact phase post | UNAVAILABLE; P00-GAP-001/007 retained |
| Authority | Developer-supplied P02 reviewer PASS WITH ACCEPTED LIMITATIONS and APPROVED - PROCEED WITH P03; exact attributable approval record and owner/reviewer identities outstanding |
| Code repository | https://github.com/Redsky-LLP/Project-27---E-commerce |
| Accepted starting SHA | 2036b175824db2895ae0f97c6d337f85ed39f748 |
| Phase branch | p03/delivery-cart-reservation |
| Execution disposition | AS WRITTEN, 12/12; no scope split or phase expansion |
| Entry Repomix | 1.18.1, 102/102 selected text paths, 129 tracked, 27 documented exclusions |
| Entry SHA-256 | 7571fab0b888ea5e986d0a14463ad9d6463a83e248c882b1043eb1d9d3f4614c |
| Entry manifest SHA-256 | c752ba802a744464449e55661465dfecf2768fa4838cde62aaa3f3a97e86ca0c |
| Runtime source checkpoint | P03_08 candidate: 48 exact changed-path blob IDs, 160 exported files; not final Git SHA |
| Actual final tested SHA, exact final diff, remote CI | PENDING; bind separate post-commit report |
| Final Repomix, manifest, coverage, hash and exclusions | PENDING fresh exact-source generation |
| Independent evidence/reviewer date and decision | NOT_YET_PROVIDED |

P02 production limitations and accepted browser/evidence qualifications
remain. D04/D05 actual policy approval/fallback disposition is unavailable;
the demonstrated behavior is restricted synthetic only.

## Acceptance evidence matrix

All PASS labels in this matrix qualify developer technical execution of
the P03_08 uncommitted candidate; they do not establish unconditional
VA/GC acceptance, policy approval, independently verified screenshots or
a final tested SHA. See VALIDATION_EVIDENCE.md for precise log names,
actual outputs, command drivers, SHA-256 and screenshot inventory.

| Requirement / validation | Actual owning paths / focused tests | Observed developer technical result | Status and evidence level | Limitations |
|---|---|---|---|---|
| BR-009 / VA-009 | delivery_services.py evaluate_delivery; public_views.py check_delivery; cart_services.py cart_snapshot; test_public_delivery.py, test_public_cart.py | Exact selected in-stock public SKU allow/deny, override, malformed/unmatched, current rule and publication; shared cart evaluator; demo public readback PASS | Technical PASS, DEVELOPER_REPORTED; 01-06, 11-12 screenshot files reported | D04 and independent visual proof unresolved |
| BR-010 / VA-010 | delivery_services.py save_delivery_rule/evaluate_delivery; models.py DeliveryRule/DeliveryRuleChange, 0007; delivery_forms/views/urls/templates; test_delivery_rules.py | Store/category/product/variant precedence; explicit allow/deny; ambiguity and absent blocked; exact six ASCII digits; owner, immutable key, revision, audit, replay and denied staff/CSRF tested | Technical PASS, DEVELOPER_REPORTED; 07-09 reported | No real policy/merchant coverage authority or independent UI inspection |
| BR-011 / VA-011 | cart_services.py change_cart/cart_snapshot; cart_views.py; 0008; cart.html; test_public_cart.py, test_public_quote.py | All affected lines, single shared exact rule/revision illustrative fee/ETA; mixed deny/different-rule blocked; pickup absent and forged method rejected | Technical PASS within restricted scope, DEVELOPER_REPORTED; 11-12 reported | D04 fee composition and pickup open; no approved pickup implementation claimed |
| BR-012 / VA-012 | public_pricing.py with_display_prices; quote_services.py calculate_quote/quote_command/require_confirmed_quote; 0009; quote.html; test_public_quote.py | One pricing instant, exact INR components and inclusive INR 2400 fixture; stale price/sale/policy/quantity/time fresh unconfirmed quote; extra/client-tampered money rejected; demo simulated shift INR 1900 to INR 2500 | Technical PASS, DEVELOPER_REPORTED; 14-16 reported | D05 tax/calculation approval open; no real tax rate or payable order |
| BR-013 / VA-013 | reservation_services.py reservation_command/expire_reservation/expire_due_reservations; 0010; stock_services.py/stock_views.py; reservation.html; expire_shop_reservations.py; test_public_reservation.py | Two synchronized distinct PostgreSQL sessions one final unit/one hold; release replay once; negative/duplicate/foreign/stale guards; demo actual expiry 1 then 0 and exactly [+1,-1] movements, on-hand and ledger unchanged, stock restored | Technical PASS, DEVELOPER_REPORTED; 10,13,17-23 reported | No operational scheduler, order consumption or independent browser proof |
| BR-036 / VA-036 | delivery_forms.py, delivery_views.py, delivery_services.py, catalogue/urls.py, delivery_index.html; test_http_owner_manual_editor_create_edit_history_and_csrf, test_staff_direct_route_denied_and_no_bulk_or_pickup_command | Manual owner editor, audited versioned change, replay/negative routes tested; developer reports manual UI/history and bulk withheld | Conditional bulk branch NOT_APPLICABLE to executed restricted scope; manual editor technical PASS, DEVELOPER_REPORTED | Formal D04 separate bulk go/no-go and reviewer disposition pending; no staged PIN import implemented |
| GC-03-01 | test_public_reservation.py ReservationConcurrencyTests.test_gc_03_01_policy_two_independent_buyers_one_unit_and_expiry_replay and actual owning service paths above | Allowed/denied/override/absent PIN, unsupported mixed cart and pickup, confirmed quote and two unique DB backend PIDs race under barrier; one winner, conflict loser, exactly one release at boundary replay; actual elapsed expiry demo confirms terminal stock | Technical PASS, DEVELOPER_REPORTED; complete integrated visual gate NOT_VERIFIED | Browser screenshots are reported but not inspected; serial browser sequence is not concurrency proof; policy owner disposition pending |

## Regression, populated upgrade and evidence

- P03_04 through P03_08 incremental focused/full counts: 11/153,
  22/164, 36/178 (corrected P03_06a), 50/192, 67/209. Exact durations
  and historical P03_06 failure retained in VALIDATION_EVIDENCE.md.
  Corrected P03_08 isolated PostgreSQL run: **67/67 (29.300 s)**,
  **209/209 (67.735 s)**; accepted 142 inherited tests included.
  Migration and system consistency, no default rules, runtime grants,
  denied DDL, seed replay and isolated cleanup passed in developer logs.
- Populated P02 upgrade same disposable database through 0007-0010:
  **18/18 selected legacy business/user tables, 98 records**; selected
  canonical rowset digest before/after and recomputed match
  `35273965af3e6826f6bcf09ef564deb9c333650376b643c2fb854f1c16bc4a84`.
  New tables empty and existing reserved=0; original pricing/import
  retries, price, sale, aliases, metadata, grants and balances retained.
  Exact field projection limits and log in evidence, not whole database
  byte-equivalence or production restore.
- Synthetic HTTP/DB demo Start, Reprice, VerifyHold, Expire, Verify passed;
  actual expiry worker executed and replayed; readback same physical
  on-hand/ledger. Developer reported all 23 requested browser files with
  lengths. No image pixels, independent browser runner/width/keyboard
  proof, approvals or sensitive-content inspection established by count.
- Source comparison to exact P02 entry: 48 candidate changed/added paths,
  31 added and 17 modified before these completion docs. Delivery rules,
  session cart, quote, reserved balance and commitment movement migrations
  0007-0010, actual owning services/UI and five focused test modules.
  No P02 test deletion, existing migration rewriting, dependency,
  Compose/CI or new grant-vocabulary change. Final docs do not modify
  implementation. Final exact commit diff inspection required. Source
  inspection is not independent execution.
- Preserve initial P03_06 failed cart-line insertion and P03_06a
  correction original logs; checkpoint driver rejection of old script
  is distinct from runtime regression. No application blocker observed
  in executed synthetic technical tests. Final exact-commit validation
  and reviewer evidence qualification remain pending.

## Scope decisions, risk and governance

- Use bounded synthetic exact PIN scope policy (variant > product >
  single applicable category > store; no match, explicit deny, multiple
  applicable category rules block). Owner-only management; no inferred
  staff permission. Rule identity immutable, explicit fee/ETA. No
  unapproved pickup or bulk import. Same exact effective rule/revision
  required on all lines before a synthetic cart delivery charge is shown.
- Shared server pricing with regular/scheduled sale, inclusive fixture
  and zero additional tax only. Ten-minute quote; five-minute reservation
  cap with server-time replay-safe expiry; no consumption or order.
  D04/D05 actual decisions/fallback authority remain outstanding, not
  implicitly supplied by progression text. No external commercial use,
  carrier calls, payment execution, customer export or production
  scheduling/deployment. Prior accepted P00-P02 paths preserved.
- UI reference disposition ADAPT generic product PIN and cart/status
  patterns only. No reference-led architecture/schema/API/scope change;
  source-led required UI modifications limited to scoped delivery, cart,
  quote, availability and manual merchant/stock screens. Actual tested
  screenshots are independently unverified; no standalone keyboard
  evidence or independently measured 390px proof in inventory.
- Consolidated GAP_REGISTER.csv carries inherited governance, artifact
  access, UI runner and CI maintenance issues with original status;
  P03-GAP-001/002/003/004 recorded. CUSTOMER_QUESTIONS.md separately
  retains D04/D05 and D01/D03/D07 at applicable gates plus later D06/D08/D09.
  No new customer scope posed; unresolved dependencies explicitly retained.
- Stop demo after screenshots and final verify; retain original logs
  and files. Final Stop output not yet supplied at preparation. Private
  disposable credentials are not review evidence; manually inspect all
  logs/images for secrets and identifiers before sharing.
- Final steps: inspect exact staged diff, commit on P03 branch, run
  isolated focused/full validation bound to clean final SHA, regenerate
  sanitized phase-scoped code-only Repomix and complete tracked inventory,
  compare manifest, verify SHA-256 and exclusions; run secret scans
  history/source/evidence; push only P03 branch, verify remote SHA and
  CI job. Provide immutable ZIP and approved independently accessible
  evidence location, not app-repo artifact pollution. No new evidence
  repository created without authorization. Preserve P00-P02 originals.

## Reviewer decision

Developer recommendation: ready for exact-commit validation and
independent review with recorded policy and verification limits.
Independent decision and authorized owner disposition NOT_YET_PROVIDED.
Do not infer closure, next-phase permission, unconditional acceptance,
merge approval or release. The current approved phase remains
authoritative; neither UI references nor reviewer improvement
suggestions authorize changes to the architecture, code contracts or
future phase placement.
