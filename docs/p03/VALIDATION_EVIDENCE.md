# P03 - Validation and evidence history

Historical entry status: NOT_RUN. The dated execution sections below
record later developer results; see the completion report for current
qualified status. This document does not certify independent acceptance. See PHASE_ENTRY.md for verified
uploaded-source consistency and retained P02 predecessor evidence.

| Validation | Entry status | Planned evidence |
|---|---|---|
| VA-009 | NOT_RUN | Actual product-selected SKU allowed/denied result and cart parity |
| VA-010 | NOT_RUN | Authorized manual PIN changes, scoped versioning, precedence, malformed/missing/deny, denied roles |
| VA-011 | NOT_RUN | Mixed cart affected lines and charge/ETA, unapproved pickup absent or denied |
| VA-012 | NOT_RUN | Current server quote, sale expiry and stale confirmation, altered money ignored/rejected, component reconciliation |
| VA-013 | NOT_RUN | Two concurrent independent PostgreSQL sessions, one last-unit hold, expiry/release replay, no negative availability, protected negative adjustment and persistent row readback |
| VA-036 | NOT_RUN | Conditional bulk scope pending D04; manual editor and disabled mutation proof required before NOT_APPLICABLE |
| GC-03-01 | NOT_RUN | Integrated exact PIN, rule precedence, mixed cart, pickup boundary, quote and one-winner/release-once sequence |

Record actual owning-service focused tests and full local and CI counts,
exact candidate SHA, commands and exit codes, actual DB row/readback and
migration consistency, populated upgrade continuity including accepted
catalogue/stock/permissions, audit/denial, seed replay and health. Require
fresh exact final Repomix, manifest, inventory, direct P02-to-P03 diff,
checksums and source/history/evidence scans. Preserve original failed logs.

Capture actual tested browser evidence at 390px and desktop with keyboard
focus, selected SKU and PIN result, affected mixed lines, quote components
and explicit reprice consent, unavailable quantity, denied/unapproved
pickup and merchant rule permission states. Do not show private user data.
Compare rendered amounts to stored server quote and verify visual/access
qualification separately from automated tests.

Evidence classifications: predecessor source/CI independently confirmed
according to supplied reviewer text; P03 entry artifacts checked by the
assistant against uploaded bytes/manifest; developer-reported Gitleaks
and branch execution; source-inferred dependency analysis; P03 validation,
final tested SHA and independent P03 reviewer decision unavailable.
Retain P02 browser, evidence-publication and upgrade-log limitations
rather than treating new P03 evidence as retroactive P02 verification.

## P03_04 - Manual rule checkpoint

Implemented additive migration 0007_delivery_rules, owner-only manual
create/edit/history, exact PIN evaluator and focused
catalogue.test_delivery_rules checks. No product-detail PIN endpoint,
authoritative cart, quote, holds or checkout yet. VA-010 and the withheld
manual/bulk boundary of VA-036 have planned focused proof; no full VA or
GC pass is claimed before actual PostgreSQL execution. Run Django system
check, migration consistency, focused tests and inherited regression
against an isolated project. Record actual log and exit status.

### P03_04 executed results (23 December 2026)

Developer-supplied Windows Docker/PostgreSQL execution output at the
uncommitted candidate passed the 17 changed-path Git blob identity
checks, exported 142 files (129 accepted, 13 added), applied migration
0007, system check, no pending migrations, runtime grants/denied DDL,
P00 seed/replay (4 unchanged) and zero default delivery rules or changes.
Focused delivery rule tests: **11/11 PASS (2.887 s)**. Full PostgreSQL
regression: **153/153 PASS (63.617 s)**. Disposable database, network
and volume cleanup passed. Preserve the original log:
`delivery-rule-validation-20261223-132202-465b7d91.log`.
Project: `fayis-p03-rules-20261223-132202-465b7d91`.
Patch SHA-256:
`12f6ffee05e42d3f0b0512eabfa6aebd33597babb2e86ef9a80780e35b7daea6`.
Validation script SHA-256:
`6606b2510e34f67ff0dc3f17fbf2c9ac5b8791f08091a5a13a81dbe8ba7bf1dc`.
PowerShell native stderr wrapper lines occurred, but verified test counts,
Django OK, successful exit and checkpoint pass were present. Source/test
identity is developer-reported from pasted output; actual full log
artifact, browser and independent reviewer verification remain pending.
This establishes the scoped technical checkpoint, not phase acceptance.

## P03_05 - Selected-SKU advisory PIN check

Added a POST-only, CSRF-protected, no-store storefront action for the exact
selected published and currently available SKU. The same store lock as
the existing catalogue/stock/policy commands keeps the current public
selection and rule readback consistent. The shared delivery evaluator
supplies allowed/blocked outcome and explicit synthetic charge/ETA, with
no internal policy identifiers. Unknown, malformed, duplicate or
tampered request fields, unavailable SKU, no match, explicit deny,
ambiguous policy, sold-out, private/draft, withdrawn and former-slug
mutation paths fail closed. Valid PIN is re-displayed only in the
non-indexable response; no PIN in query URL or session, no cart/stock/rule
mutation, quote or reservation. Existing P02 one-unit advisory selection
is preserved independently of this check. Later authoritative cart must
re-evaluate the same delivery rules and all quantities, current price and
stock before quote/reservation. No live policy or pickup activated.

Planned focused proof: `catalogue.test_delivery_rules` (11) plus
`catalogue.test_public_delivery` (11), full regression expected 164.
P03_05 runtime and UI inspection NOT_RUN at patch preparation; record
actual outputs before proceeding. VA-009 cart/checkout parity and
GC-03-01 remain pending their owning later implementation checkpoints.

### P03_05 executed results (23 December 2026)

Developer-supplied validation transcript reports all 23 changed-path Git
blob checks, 144 exported files, migration/system/grant checks, seed replay
and isolated cleanup passed. Focused PostgreSQL: **22/22 (14.477 s)**;
full regression: **164/164 (106.192 s)**. Preserve original log
`product-pin-validation-20261223-134012-19f435de.log` from
`fayis-p03-pin-20261223-134012-19f435de`. Patch SHA-256
`776b28868c8e9fed72f4e9491ea9b647b616a1988b38a58bc7eedd2fb44c5435`;
validation script SHA-256
`23c8dca45c0bc3bf29a6db82cb71916a2c6ffb245478ff1132249cc42f6e78e0`.
Developer transcript verified for reported counts and terminal success,
not independent execution or full reviewer artifact/visual verification.

## P03_06 - Authoritative cart checkpoint

Additive migration 0008: server-bound session cart, exact SKU line with
bounded quantity, opaque line reference and operation/revision receipt.
HTTP add, quantity update, remove and cart PIN mutations require POST and
CSRF, strict fields and latest cart revision; replay is payload-bound.
Server-owned session binding uses the validated Django session key hash;
session rotation invalidates access to old cart. The old P02 advisory
intent route remains unchanged; the product action now enters the actual
P03 cart. The product PIN check remains advisory and does not persist PIN.
Cart PIN is stored only in the synthetic server cart, never a URL; do not
use actual customer addresses/PINs or commercially activate this flow.

All current cart line prices use accepted P02 effective price at one
instant; quantities and availability are checked without reserving stock.
Unknown or withdrawn products are not disclosed; opaque line reference
allows removal. The same delivery evaluator checks each public line with
current policy; unsupported items are explicit, absent/malformed PIN and
unapproved pickup are blocked. Under the conservative temporary preview,
a combined illustrative charge and ETA appear only when every line
resolves to one identical effective rule and revision. Distinct rules
are blocked even if numerical terms match. This is stricter than the
proposed D04 fallback; no payable quote, tax determination, payment or
reservation exists. D04/D05 remain OPEN. No new role permissions or bulk
import introduced. Technical limits: 99 units per line and 50 distinct
lines; not customer-approved commercial limits. Stock remains physical
on-hand, until the later reservation checkpoint implements held balances.
Session/cart expiry and retention remain synthetic operational concerns
for the owning gates; no live session recovery policy is asserted.

Planned PostgreSQL proof: 14 cart tests plus 22 earlier P03 delivery tests
(36 focused), expected 178 full regression. Runtime/visual verification
NOT_RUN at patch preparation. Full VA-009/011/012/013 and GC-03-01
remain pending quote, reservation, integrated and browser evidence.

### P03_06 initial execution and P03_06a correction (23 December 2026)

Developer-supplied validation transcript reports 36 focused tests executed
in 11.445 seconds, FAILED with 12 errors. Reported PostgreSQL integrity
errors identify a missing required cart_id in the new cart-line insert
(creating on a filtered queryset does not implicitly apply its filters).
The full regression did not execute. Isolated environment cleanup was
reported successful. Retain the original failure log:
`authoritative-cart-validation-20261223-135648-69465cd1.log`;
project `fayis-p03-cart-20261223-135648-69465cd1`.
Original patch SHA-256:
`40b9aadb1da7e6c80a9064e12f78d2fa90282797378ca8e9a9e40a8cfb2f43c8`.
Original validation script SHA-256:
`e6c209e88b2c08255ec1ef24b6f988cf191be9eb4bdbc61c4050bb753ce345b7`.
P03_06a explicitly binds the line creation to the already resolved,
session-scoped and locked cart. No migration, constraint, test, scope,
pricing or delivery-policy relaxation. Existing tests cover successful
line creation, session isolation and unique line constraints; rerun the
same 36 focused and expected 178 full tests on the corrected exact
candidate. Correction runtime result NOT_RUN until actual execution.

### P03_06a executed results (23 December 2026)

Developer-supplied split validation transcript reports all 28 candidate
Git blob identities verified, 149 exported files (129 accepted, 20 added),
successful migrations through 0008, Django system/migration checks and
runtime grant checks. The corrected candidate completed 36/36 focused
PostgreSQL tests (14.271 s), 178/178 full regression (70.699 s) and
isolated environment cleanup. Preserve the detailed original log:
`authoritative-cart-fix-validation-20261223-141401-db73fe5a.log`.
Project `fayis-p03-cartfix-20261223-141401-db73fe5a`.
Corrective patch SHA-256:
`d520a93a22651ac207f6cccaa9d44f7f5add522cd8baf0f1e303171764de5332`.
Corrected validator SHA-256:
`58de65875a6ed8664dd4005f901f67ee0a59595fab3f8fbd51c65b310b34ade3`.
Preserve the initial failed P03_06 log alongside this result, rather
than rewriting the historical disposition. Developer transcript reports
success, not independent reviewer execution or browser acceptance.

## P03_07 - Versioned synthetic server quote and repricing

Migration 0009 adds immutable-by-owning-service quote versions, frozen
line/component amounts, delivery rule/revision snapshots, currency,
calculation-policy identity, cart revision, expiry and confirmation
time. Quote operation receipts bind session-owned cart, operation ID,
action, requested version/reference and revision; exact replay returns
the original outcome without another version or confirmation update.
POST-only CSRF-protected command accepts no client amount, currency,
delivery charge or tax. The owning service uses the existing single
store lock and current cart/effective SKU price and delivery evaluator.
Every line and total must remain eligible. Quote version increments
only on fresh issue or stale reissue; latest eligible version only is
displayed. Old confirmations are historical and cannot authorize a
different or stale version. A stale confirmation with a still eligible
cart returns a new unconfirmed quote and explicit conflict; an ineligible
cart is blocked. No stock change, hold, order, payment or checkout yet.

Restricted synthetic policy `p03-inclusive-fixture-v1`: current published
INR prices are inclusive for arithmetic demonstration; regular subtotal
minus scheduled-sale discount equals item subtotal, then add one explicit
delivery charge (only one shared matching rule/revision). Additional
tax is zero **for fixture arithmetic only**, not a claimed tax rate or
statutory component. Approved document example INR 2400 inclusive and
zero delivery charge remains INR 2400; synthetic charge example INR 100
is separately exercised. No coupons, real GST split, tax rate or external
billing. Technical quote lifetime 10 minutes, inclusive issue, exclusive
expiry; any current price/stock revision/delivery rule change or cart
revision invalidates the basis even before expiry. The former quote
remains in evidence; current UI hides stale quote totals, exposes clear
recheck prompt and requires explicit confirmation. Rule composition,
tax/discount policy, commercial expiration and retention remain D04/
D05 decisions. No assumption of live authorization.

Planned focused PostgreSQL tests: 36 previous plus 14 quote tests = 50;
expected full regression 192. Exercise inclusive/charged fixtures, active
sale expiry before TTL, exact TTL, stale quantity and price, rule changes,
withdrawal, stock denial, wrong session and tampered fields, replay,
database arithmetic constraints and no GET/CSRF/index exposure.
Runtime and visual checks NOT_RUN at patch preparation. VA-012 technical
proof and integrated GC-03-01 remain pending actual execution. P03_08
must call current-confirmed quote validation under its reservation
transaction and implement active holds/stock revalidation/expiry replay.

### P03_07 executed results (23 December 2026)

Developer-supplied validation transcripts and terminal output report all
32 changed-path Git blob identities verified, 153 files exported (129
accepted, 24 added), successful 0009 migration, consistency and runtime
grant checks, 50/50 focused PostgreSQL tests in 18.575 s, 192/192 full
regression in 51.541 s, isolated cleanup and checkpoint success. Retain
`server-quote-validation-20261223-152257-3b7895fd.log` from project
`fayis-p03-quote-20261223-152257-3b7895fd`.
Patch SHA-256:
`63964e0fc7c138bb75e7fc08ad963ed41c17e5232f0bd82d66a3ca56b8373608`.
Validator SHA-256:
`541ac0df82614e59bf012866e53761cf025646daa2ae01f88346718c61b59781`.
This is developer-reported exact-candidate automated proof, not
independent reviewer execution or visual inspection.

## P03_08 - Reservation commits, terminal release and expiry

Migration 0010 preserves existing physical stock and adds a zero-initialized
reserved counter with PostgreSQL constraint 0 <= reserved <= on_hand.
Available quantity is on_hand minus the persisted commitments. Browse,
search/filter cards, exact product, advisory PIN/intent, cart quantities,
quotes and merchant stock screens read the same availability boundary.
Physical stock ledger and its revision remain separate from the commitment
movement ledger; stock adjustments cannot reduce physical quantity below
reserved. Merchant stock history shows scoped commitment movements under
the existing stock-view grant; no customer/session binding exposed there.

The reservation command is POST/CSRF protected, cart-session owned,
version/reference and request-fingerprint bound. It only reserves an
explicitly confirmed latest unused quote and re-evaluates its current
price, delivery, quantity and expiry at one server instant. The existing
store lock precedes deterministic ascending variant PK row locks, with
pre/post reconciliation of active reservation lines and reserved balance.
All hold lines, movements and receipt commit atomically, or none do.
Unique quote/hold and conditional unique active cart, version and
movement constraints prevent duplicate active holds and duplicate releases.
A hold freezes cart edits and new quote actions until terminal release.
Physical on-hand/ledger are not decremented by reserve or release.

Restricted technical hold lifetime: five minutes capped by the confirmed
quote's expiry; no extension, consumption, order or payment in P03.
Active revision 1 transitions only to released or expired revision 2.
Expiry at the exclusive deadline uses the server clock, returns prior
terminal state on retry, and never releases a second time. If a deadline
passes before expiry processing, commitments remain conservatively counted
until the actual guarded transition; the cart explicitly reports this and
allows release (classified expired). Read-only requests do not mutate
inventory. `python manage.py expire_shop_reservations --limit 100` is the
bounded internal worker command; no production scheduling or exposure of
expiry write routes. Expiry/release movements update only commitments.
A terminal hold requires a fresh quote/version for any new hold. A changed
or withdrawn product cannot bypass publication or release authorization;
the owner's hold may be released without redisclosing private SKU details.

Planned proof: 17 reservation tests plus prior 50 = 67 focused, expected
209 full PostgreSQL. Includes actual integrated GC-03-01 (explicit
variant allow over store deny, denied/missing PIN, withheld pickup,
blocked mixed cart; two distinct PostgreSQL backend sessions synchronized
on final-unit reserve; one winner; one effective expiry release on replay),
multi-line rollback, current price/delivery/stock denial, session/CSRF,
manual and timed release, replay, DB bounds/duplicate movement and
merchant protected stock. Runtime and browser evidence NOT_RUN at this
patch preparation. D04/D05 final policy, synthetic retention and worker
scheduling remain open/limited; no production availability claim.

### P03_08 executed results (23 December 2026)

Developer-supplied validation logs identify project
`fayis-p03-reserve-20261223-154339-8d262691`, all 48 changed-path blob
IDs and 160 exported files (129 accepted plus 31 additions). Candidate
migrations through 0010, checks, runtime grants/denied DDL, seed replay,
isolated cleanup and terminal checkpoint passed. Focused PostgreSQL
**67/67 PASS (29.300 s)**; full **209/209 PASS (67.735 s)** including
142 inherited tests. The integrated
`ReservationConcurrencyTests.test_gc_03_01_policy_two_independent_buyers_one_unit_and_expiry_replay`
passed on two distinct PostgreSQL backend sessions, synchronized with a
barrier: one hold winner, conflict loser, physical ledger unchanged, one
effective release when expiry is replayed at the test clock boundary.
This is developer-executed technical evidence, not independent acceptance.
Retain original log `stock-reservation-validation-20261223-154339-8d262691.log`.
Patch SHA-256:
`61f8cba0a580704e50342fe2ea9f2fe400ae642c9065876605ef5e454f86499a`.
Validator SHA-256:
`fce53fd87be46e1cd3bb3f5b595ca9aec0d45402203e5eeefea91d3d00fb4f28`.

The developer accidentally invoked the older P03_05 validator after
applying P03_08; its exact-path guard rejected the newer candidate before
Docker. Preserve any available original transcript as an invocation
failure, not a failed P03_08 application test. The correct P03_08 run
above superseded that invocation, with no rollback or relaxation.

## P03_09 - Populated accepted predecessor upgrade

Executed 23 December 2026. Driver
`P03_09_populated_upgrade.ps1`, SHA-256
`72954b0d14487665c1a87f7af334b46778df0a720fa8d2e1e13dd5a9fc4d30c8`.
Isolated project `fayis-p03-upgrade-20261223-161330-aaf5319a`; log
`populated-upgrade-20261223-161330-aaf5319a.log`. Exact accepted P02
archive and P03_08 candidate exported separately with unique image tags.
The same disposable database, initially through 0006, was populated using
accepted catalogue, import, stock and grant services before four additive
migrations 0007-0010. Fixture: 4 products, 6 variants, 17 physical units,
3 ledger rows, actual mixed import, revoked grant, active sale, metadata
and two canonical aliases.

Observed: **18 selected legacy business/user tables, 98 records**;
canonical rowset fingerprints before and after match, independently
recomputed by the PowerShell driver from ASCII canonical JSON:
`35273965af3e6826f6bcf09ef564deb9c333650376b643c2fb854f1c16bc4a84`.
Field-level legacy model projection excludes auth password fields and the
new reserved field; schema/system metadata are not a claim of complete DB
byte-equivalence. All 11 new domain tables were empty; all preexisting
variants reserved=0, available=on_hand; active sale/aliases/metadata,
published/private boundaries, price/import replays and revoked grant
preserved. Missing delivery rule fails closed, pickup absent. Django
check, no changes detected, runtime grants and explicit denied DDL
passed; isolated volume/network/container removed. Driver terminal
result P03_09 POPULATED P02 TO P03 UPGRADE PASSED. No extraction failure
on this run. Developer-reported evidence, not independent reproduction
or production restore proof.

## P03_10 - Isolated synthetic service/HTTP demo and browser inventory

Driver `P03_10_storefront_demo.ps1`, SHA-256
`a38699cef2e18b3df8c3d7633b01399d5d6982301ae07cd6243b5c380e68f28d`.
Project `fayis-p03-demo-20261223-162600-6291ed65`; retained log
`storefront-demo.log`, screenshot directory `ui/`. Loopback port 8013.
Docker Desktop server 29.9.2. Same 48-path candidate and accepted P02
predecessor identity; synthetic local database, no production data. Start
23 December; Reprice, VerifyHold, Expire, Verify and inventory 24 December
2026. Existing stopped containers were identified and restarted without
recreating their volume after a duplicate Start was rejected. Keep that
history if available; no application defect is inferred from the restart.
No Stop result yet at documentation preparation.

Observed developer transcript:
- Start: 3 published products, 1 draft, 6 variants, 9 physical units,
  6 scoped rules. Allowed/denied override, absent/malformed PIN, pickup
  disabled and draft hidden; live, ready, shop HTTP 200.
- Fixture PIN 012345 store allow INR 100/3 days; TABLE variant deny.
  PIN 123456 store deny, Chairs category allow INR 150/5 days, Chair
  product deny, WALNUT variant allow INR 75/2 days. NATURAL denied at
  123456. Unmatched 999999 and malformed 12345 blocked. These are
  synthetic rule instances, not an approved merchant coverage policy.
- Reprice: actual authorized catalogue withdraw/schedule/publish
  moved the synthetic sale window to the past; version 1 at INR 1900
  unchanged, next quote INR 2500. This is a simulated schedule change,
  not elapsed sale time. Natural time-boundary pricing and stale
  confirmation are exercised by PostgreSQL tests.
- VerifyHold: on_hand=1, reserved=1, available=0; active revision 1;
  movement [1,1,0,1]; physical ledger rows=4.
- Expire: actual server expiry (2026-12-24T08:13:11.680729+00:00),
  no timestamp modification. First command reservations_expired=1;
  second reservations_expired=0; exact terminal expiry replay unchanged.
  Expired revision 2; on_hand=1, reserved=0, available=1; movements
  [[1,1,0,1],[2,-1,1,0]]; physical ledger rows=4 unchanged.
- Verify: same expired row/balances/movements; public policy and visibility
  readback repeated; live, ready and shop HTTP 200. P03 DEMO VERIFY PASSED.
- Browser sequence is a sequential independent-session demonstration,
  not proof of simultaneous reservation competition; the automated
  PostgreSQL test above exercises the two concurrent sessions.

### Developer-reported PNG inventory (24 December 2026)

23/23 requested filenames reported with nonzero lengths; observed inventory
below. Contents, independent runner, image signatures, actual viewport
width, accessibility/keyboard and sensitive-data checks remain separate.
Filename/count does not prove an expected page/result or a passed visual
gate. No standalone keyboard-focus screenshot was in the reported list;
record this qualification, do not infer it was exercised. Do not publish
credentials, session/cookie values, secret configuration or real data.

| File | Bytes | Requested evidence (not content inspection) |
|---|---:|---|
| 01-mobile-pin-allowed.png | 72167 | Walnut PIN 012345, INR 100 / 3 days |
| 02-mobile-pin-override.png | 72144 | Walnut PIN 123456, INR 75 / 2 days |
| 03-variant-pin-denied.png | 112294 | Natural PIN 123456 denied |
| 04-unmatched-pin.png | 128607 | Unmatched 999999 denied |
| 05-invalid-pin.png | 79867 | Browser input validation for malformed PIN; server check separately tested |
| 06-sold-out-variant.png | 95392 | Sold-out Charcoal |
| 07-merchant-delivery-rules.png | 96634 | Existing scoped rules, pickup/bulk withheld |
| 08-manual-pin-rule.png | 107680 | Owner manual rule editor |
| 09-pin-rule-history.png | 75287 | History for separate synthetic rule |
| 10-stock-before-reservation.png | 54774 | Walnut 1/0/1 |
| 11-mixed-cart-denied.png | 96530 | Walnut allowed, Table denied |
| 12-mixed-cart-allowed.png | 95732 | Walnut and Shirt; shared-rule fee once |
| 13-quantity-rejected.png | 115573 | Attempt quantity 2 with one unit |
| 14-initial-server-quote.png | 92387 | INR 1900 before schedule change |
| 15-stale-quote-rejected.png | 90700 | Stale confirmation, new unconfirmed quote |
| 16-repriced-quote-confirmed.png | 117605 | Explicit new INR 2500 confirmation |
| 17-second-buyer-confirmed.png | 73389 | Separate customer session quote |
| 18-stock-reserved.png | 108558 | First buyer's hold |
| 19-second-buyer-denied.png | 79351 | Second buyer rejected |
| 20-merchant-reserved-balance.png | 91104 | Walnut 1/1/0 |
| 21-reservation-expired.png | 102610 | First buyer terminal expiry |
| 22-stock-restored.png | 82345 | Walnut 1/0/1 restored |
| 23-reservation-movement-history.png | 91838 | Commitment plus release audit |

Final exact-commit source/evidence scan, Repomix, CI, artifact access,
Stop readback and owner/reviewer decision remain outstanding at this
checkpoint. Retain developer logs and timestamps; do not replace them
with reconstructed results.
