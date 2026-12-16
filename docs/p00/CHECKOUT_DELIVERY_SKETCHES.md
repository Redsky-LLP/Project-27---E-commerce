# Checkout and delivery sketches

> DESIGN ONLY — NOT IMPLEMENTED IN P00. These sketches preserve later-phase
> boundaries and do not authorize routes, schemas, provider calls or UI.

## Future checkout boundary

```text
shopper browser
    |
    | cart identity + requested lines (never authoritative money)
    v
Django quote/checkout service
    |-- recompute current variant, price, policy and exact delivery result
    |-- return a new quote when accepted inputs changed
    |-- future transaction: lock stock -> reserve -> immutable order snapshot
    v
PostgreSQL authority
    |
    +---- after commit: future hosted-payment/notification adapters
                      (never called while inventory locks are held)
```

The browser cannot set payable amount, stock outcome or payment state. Future
retries bind an idempotency key to the normalized payload. Provider redirects
never mark an order paid. None of these tables or commands exists in P00.

## Future delivery decision

```text
normalize exact six-digit PIN
        |
selected variant rule?
        | no
product rule?
        | no
approved category rule?
        | no
store rule?
        | no
      DENY

At the selected effective level: explicit deny -> DENY.
Pickup is evaluated independently and must be explicitly allowed.
Ambiguous category, fee, ETA or mixed-cart policy -> BLOCK pending D04.
```

This is the proposed precedence from the Product Bible. D04 must approve final
category conflict, charge, ETA, mixed-cart and pickup behavior before P03.

## Reference tasks observed

The standalone synthetic HTML was reviewed only as a task reference.

Storefront tasks:

- Browse and search published products by collection/category.
- Read selected SKU, description, regular/sale price and stock indication.
- Add/remove quantities and see empty/sold-out states.
- Choose delivery or pickup and enter an exact six-digit PIN.
- Review a server-owned quote before a future COD/sandbox checkout.
- Read a confirmation/status result without exposing internal identifiers.

Merchant tasks:

- Review catalogue publication and stock state.
- Maintain delivery policy through later authorized controls.
- Operate an order queue with payment and fulfilment shown separately.
- Pack, dispatch or mark pickup only through permitted transitions.
- Review scoped customer/settings/report/audit surfaces in their owning phases.

P00 implements none of these commercial tasks. Its synthetic listing proves
only template, process, PostgreSQL and health wiring.
