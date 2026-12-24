"""Synthetic fixed-point quote authority; no payment, order or stock hold."""
import hashlib
import json
import re
import uuid
from datetime import timedelta
from decimal import Decimal

from django.db import transaction

from .cart_services import cart_snapshot, current_cart, lock_store, MAX_REVISION
from .models import ShopCart, ShopQuote, ShopQuoteCommand, ShopReservation
from .public_reads import SYNTHETIC_STORE_ID
from .services import CatalogueConflict, CatalogueInvalid

# Restricted fixture, not a signed merchant calculation or statutory tax rate.
POLICY_VERSION = "p03-inclusive-fixture-v1"
QUOTE_LIFETIME = timedelta(minutes=10)
ZERO = Decimal("0.00")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _money(value):
    return format(value, ".2f")


def calculate_quote(snapshot):
    """Derive every component from current owning-service reads.

    D04 restriction: same effective rule/revision on every line.
    D05 synthetic basis: displayed regular/sale amounts are inclusive;
    no additional tax is added, no tax rate/split is asserted.
    """
    if not snapshot["items"] or not snapshot["stock_ok"]:
        raise CatalogueConflict("Resolve unavailable items or quantities before requesting a quote.")
    if not snapshot["delivery_ok"]:
        raise CatalogueConflict("Confirm delivery for all items before requesting a quote.")
    regular, subtotal = ZERO, ZERO
    lines = []
    for item in snapshot["items"]:
        variant = item["variant"]
        delivery = item["delivery"]
        qty = item["quantity"]
        regular_line = variant.regular_price * qty
        effective_line = variant.effective_price * qty
        regular += regular_line
        subtotal += effective_line
        lines.append({
            "variant_id": variant.pk, "sku": variant.sku, "quantity": qty,
            "price_revision": variant.price_revision, "stock_revision": variant.stock_revision,
            "regular_unit": _money(variant.regular_price), "effective_unit": _money(variant.effective_price),
            "sale_active": bool(variant.sale_is_active),
            "discount": _money(regular_line - effective_line), "subtotal": _money(effective_line),
            "rule_id": delivery.rule_id, "rule_revision": delivery.rule_revision,
            "delivery_fee": _money(delivery.fee), "eta_days": delivery.eta_days,
        })
    fee = snapshot["delivery_fee"]
    if subtotal != snapshot["subtotal"] or regular < subtotal or fee is None:
        raise CatalogueConflict("Current quote could not be calculated.")
    basis = {
        "policy": POLICY_VERSION, "currency": "INR", "cart_revision": snapshot["cart_revision"],
        "pin": snapshot["pin"], "method": "delivery", "lines": lines,
        "regular": _money(regular), "subtotal": _money(subtotal), "discount": _money(regular-subtotal),
        "delivery_fee": _money(fee), "additional_tax": _money(ZERO), "total": _money(subtotal+fee),
        "eta_days": snapshot["eta_days"],
    }
    return {
        "basis_hash": _digest(basis), "policy_version": POLICY_VERSION, "currency": "INR",
        "lines": lines, "regular_subtotal": regular, "discount": regular-subtotal,
        "subtotal": subtotal, "delivery_fee": fee, "additional_tax": ZERO,
        "total": subtotal + fee, "eta_days": snapshot["eta_days"],
    }


def _latest(cart):
    return ShopQuote.objects.filter(cart=cart).order_by("-version").first() if cart else None


def _is_current(quote, snapshot, amounts):
    at = snapshot["priced_at"]
    return (quote is not None and amounts is not None and quote.cart_revision == snapshot["cart_revision"]
            and quote.issued_at <= at < quote.expires_at
            and not ShopReservation.objects.filter(quote=quote).exists()
            and all(getattr(quote, key) == value for key, value in amounts.items()))


def _new_quote(cart, latest, snapshot, amounts):
    version = latest.version + 1 if latest else 1
    if version > MAX_REVISION:
        raise CatalogueConflict("Quote version limit reached.")
    at = snapshot["priced_at"]
    return ShopQuote.objects.create(cart=cart, version=version, cart_revision=cart.revision,
                                    issued_at=at, expires_at=at + QUOTE_LIFETIME, **amounts)


def _owned_cart(binding):
    if not isinstance(binding, str) or not re.fullmatch("[0-9a-f]{64}", binding):
        raise CatalogueInvalid("Cart session unavailable. Reload the page.")
    lock_store()
    cart = ShopCart.objects.select_for_update().filter(
        store_id=SYNTHETIC_STORE_ID, session_binding=binding,
    ).first()
    if cart is None:
        raise CatalogueConflict("Cart unavailable. Add an item first.")
    return cart


@transaction.atomic
def quote_command(binding, *, action, operation_id, expected_revision, quote_version, quote_ref):
    if (action not in ("issue", "confirm") or not isinstance(operation_id, uuid.UUID)
            or type(expected_revision) is not int or not 0 <= expected_revision <= MAX_REVISION
            or type(quote_version) is not int or not 0 <= quote_version <= MAX_REVISION
            or (quote_version == 0 and (quote_ref is not None or action != "issue"))
            or (quote_version > 0 and not isinstance(quote_ref, uuid.UUID))):
        raise CatalogueInvalid("Invalid quote command. Reload the cart.")
    cart = _owned_cart(binding)
    fingerprint = _digest([action, expected_revision, quote_version, str(quote_ref)])
    replay = ShopQuoteCommand.objects.filter(cart=cart, operation_id=operation_id).select_related("quote").first()
    if replay:
        if replay.request_hash != fingerprint:
            raise CatalogueConflict("Quote operation differs from the original. Reload the cart.")
        return replay
    if ShopReservation.objects.filter(cart=cart, state="active").exists():
        raise CatalogueConflict("Release your active hold before requesting another quote.")
    latest = _latest(cart)
    if (quote_version != (latest.version if latest else 0)
            or quote_ref != (latest.reference if latest else None)):
        raise CatalogueConflict("Quote changed. Review the latest version.")
    if action == "issue" and cart.revision != expected_revision:
        raise CatalogueConflict("Cart changed. Review its current contents.")
    if action == "confirm" and expected_revision != latest.cart_revision:
        raise CatalogueConflict("Quote revision changed. Review the cart.")
    snapshot = cart_snapshot(binding)
    amounts = calculate_quote(snapshot)
    current = _is_current(latest, snapshot, amounts)
    if action == "issue":
        quote = latest if current else _new_quote(cart, latest, snapshot, amounts)
        outcome = "issued"
    elif not current:
        # Stale confirmation produces a fresh UNCONFIRMED snapshot only.
        quote = _new_quote(cart, latest, snapshot, amounts)
        outcome = "requote"
    else:
        quote = latest
        if quote.confirmed_at is None:
            quote.confirmed_at = snapshot["priced_at"]
            quote.save(update_fields=["confirmed_at"])
        outcome = "confirmed"
    return ShopQuoteCommand.objects.create(cart=cart, operation_id=operation_id, request_hash=fingerprint,
                                           quote=quote, outcome=outcome)


@transaction.atomic
def cart_quote_context(binding):
    """Read cart and latest eligible quote at one locked pricing instant."""
    snapshot = cart_snapshot(binding)
    cart = current_cart(binding)
    latest = _latest(cart)
    try:
        amounts = calculate_quote(snapshot)
    except CatalogueConflict:
        amounts = None
    current = _is_current(latest, snapshot, amounts)
    reservation = ShopReservation.objects.filter(cart=cart).order_by("-pk").first() if cart else None
    active = reservation if reservation and reservation.state == "active" else None
    snapshot.update({
        "reservation": reservation, "active_reservation": active,
        "reservation_overdue": bool(active and snapshot["priced_at"] >= active.expires_at),
        "reservation_operation": uuid.uuid4(),
        "quote": latest if current else None,
        "quote_stale": latest is not None and not current,
        "quote_eligible": amounts is not None and not active,
        "quote_version": latest.version if latest else 0,
        "quote_ref": latest.reference if latest else "",
        "quote_operation": uuid.uuid4(),
    })
    return snapshot


@transaction.atomic
def require_confirmed_quote(binding, *, quote_version, quote_ref, at=None):
    """Reservation checkpoint must invoke inside its owning transaction.

    Current exact version, ownership, quantity, price, delivery and expiry
    all revalidated. No provider, payment, order or reservation side effects.
    """
    cart = _owned_cart(binding)
    latest = _latest(cart)
    if (latest is None or type(quote_version) is not int or latest.version != quote_version
            or latest.reference != quote_ref or latest.confirmed_at is None):
        raise CatalogueConflict("Confirm the current quote before requesting a reservation.")
    snapshot = cart_snapshot(binding, at=at)
    if not _is_current(latest, snapshot, calculate_quote(snapshot)):
        raise CatalogueConflict("Quote changed or expired. Request and confirm a fresh quote.")
    return cart, latest
