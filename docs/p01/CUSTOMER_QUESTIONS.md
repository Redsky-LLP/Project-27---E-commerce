# P01 Customer Validation Queue

Existing P00 customer questions remain in their original record.

## Applicable carried-forward decisions

| Decision | Owner | Required disposition | Affected validation |
|---|---|---|---|
| D01 | Product lead and merchant owner | Exact permitted owner and staff catalogue grants or approved synthetic fallback | VA-002 VA-004 VA-005 GC-01-01 |
| D03 | Merchant catalogue owner and technical lead | Catalogue attributes CSV schema duplicate handling and category governance or approved synthetic fallback | VA-002 VA-003 VA-031 GC-01-01 |

Record the existing approved decision references and exact
fallback boundaries when attributable evidence is available.

Do not treat unresolved merchant policy as approved.

NO_NEW_CUSTOMER_QUESTIONS at preliminary phase entry.

## Implementation checkpoint, 21 December 2026

D01 and D03 remain open for attributable merchant disposition. The supplied
P00 synthetic fallbacks and developer-reported P01 progression are not
merchant-policy acceptance. The specific implemented fallback boundaries
are recorded in SCOPE_AND_DECISIONS.md. Resolve any applicable mandatory
dependency before dependent live or later-phase functionality.

- D01: confirm each permitted catalogue/stock action, responsible owner and
  staff grant/revocation policy. Refund and customer export authority remain
  outside P01.
- D03: confirm supported attributes, CSV mapping, row/size and duplicate
  rules, category governance and durable links, plus measured load targets.
  Do not apply the synthetic import mapping to real merchant data.
- Carried-forward D05 and D07: actual price activation, fiscal rules,
  production media/storage and deployment remain at their owning gates.

These are refinements of existing decision questions, not new requirements.
NO_NEW_CUSTOMER_QUESTIONS. No customer or decision closure is claimed.
