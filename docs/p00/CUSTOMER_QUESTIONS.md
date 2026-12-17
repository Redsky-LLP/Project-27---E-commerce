# P00 customer and owner questions

These questions are separate from technical defects. The documented synthetic
fallbacks allow isolated P00 implementation but do not answer later business
policy or authorize live use.

| ID | Decision owner | Question | Affected gate | P00 disposition |
|---|---|---|---|---|
| CQ-P00-001 | Merchant catalogue owner/technical lead | Final catalogue/import schema and measured load target? | P01/P07 | Synthetic four-row fixture only |
| CQ-P00-002 | Merchant operations owner | Delivery precedence conflicts, fees, ETA, mixed carts, pickup and bulk PIN need? | P03 | Restrictive synthetic design only |
| CQ-P00-003 | Merchant owner/accountant | Tax, HSN, rounding, invoice, cancellation and refund policy? | P03–P06 | No statutory/live billing claim |
| CQ-P00-004 | Merchant/payment owner | Gateway, COD eligibility, reconciliation and refund authority? | P04 | Fake/sandbox only |
| CQ-P00-005 | Merchant/platform lead | Hosting, region, media, backups, RTO/RPO, capacity and support ownership? | P07 | Local disposable Compose only |
| CQ-P00-006 | Merchant/support owner | Notification, consent, retry, training and stabilization boundary? | P05–P07 | No outbound channel |
| CQ-P00-007 | Merchant operations owner/Product Owner | Installation out of scope or merchant-managed manual instructions? | P05 | No installation promise |

Formal Product Owner/reviewer names, approval reference, approved instructions
repository URL and SHA, and independent verification of application source
and evidence are documentary governance gaps in the technical gap register,
not customer-policy questions.

## Post-review customer validation queue — 17 December 2026

NO_NEW_CUSTOMER_QUESTIONS.

All seven existing customer questions remain unresolved and retain their
original decision owners, affected gates and P00 dispositions.

The P00 reviewer findings concern evidence accessibility, source provenance,
attributable decision dispositions and the official completion format.

These findings are tracked in GAP_REGISTER.csv and must not be treated as
resolved customer-policy decisions.

Formal P00 closure and P01 authorization remain pending.
