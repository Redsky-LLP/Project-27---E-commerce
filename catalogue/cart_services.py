"""P03 server-owned cart quantities and delivery readback, not a payable quote."""
import hashlib
import json
import re
import uuid
from decimal import Decimal

from django.db import transaction

from accounts.models import MerchantStore
from .delivery_services import evaluate_delivery, normalize_pin
from .models import ShopCart, ShopCartChange, ShopCartLine, ShopReservation
from .public_detail import valid_sku, SLUG_PATTERN
from .public_pricing import pricing_instant, with_display_prices
from .public_reads import SYNTHETIC_STORE_ID, public_variants
from .services import CatalogueConflict, CatalogueInvalid

MAX_CART_QUANTITY = 99
MAX_CART_LINES = 50
MAX_REVISION = 2147483647


def session_binding(session, *, create=False):
    # Force the database-backed Django session to load, rejecting invalid or
    # expired cookie keys. Never accept a binding or cart ID from a form.
    session.get("_p03_binding_probe")
    if session.session_key is None and create:
        session.create()
    key = session.session_key
    return hashlib.sha256(key.encode("ascii")).hexdigest() if key else None


def current_cart(binding):
    if binding is None:
        return None
    return ShopCart.objects.filter(store_id=SYNTHETIC_STORE_ID, session_binding=binding).first()


def form_identity(binding):
    cart = current_cart(binding)
    return {"cart_revision": cart.revision if cart else 0, "cart_operation": uuid.uuid4()}


def lock_store():
    if not MerchantStore.objects.select_for_update().filter(pk=SYNTHETIC_STORE_ID).first():
        raise CatalogueConflict("The store is unavailable.")


def _bounded_quantity(quantity):
    if type(quantity) is not int or not 1 <= quantity <= MAX_CART_QUANTITY:
        raise CatalogueInvalid("Enter a quantity from 1 to 99.")


def _request_hash(action, revision, payload):
    canonical = json.dumps([action, revision, payload], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@transaction.atomic
def change_cart(binding, *, action, operation_id, expected_revision, **payload):
    """Recheck ownership, exact intent, public SKU and current quantity under
    the catalogue store lock. A successful replay never repeats the mutation.
    A rejected command rolls back cart creation, line change and revision.
    """
    if not isinstance(binding, str) or re.fullmatch("[0-9a-f]{64}", binding) is None:
        raise CatalogueInvalid("Cart session unavailable. Reload the page.")
    if not isinstance(operation_id, uuid.UUID) or type(expected_revision) is not int or not 0 <= expected_revision < MAX_REVISION:
        raise CatalogueInvalid("Invalid cart command. Reload the page.")
    shapes = {"add": {"slug", "sku", "quantity"}, "set": {"reference", "quantity"},
              "remove": {"reference"}, "delivery": {"pin"}}
    if not isinstance(action, str) or action not in shapes or set(payload) != shapes[action]:
        raise CatalogueInvalid("Invalid cart command.")
    if action in ("add", "set"):
        _bounded_quantity(payload["quantity"])
    if action == "add" and (
        not valid_sku(payload["sku"]) or not isinstance(payload["slug"], str)
        or len(payload["slug"]) > 100 or not SLUG_PATTERN.fullmatch(payload["slug"])
    ):
        raise CatalogueInvalid("Choose a valid variant.")
    if action in ("set", "remove"):
        try:
            reference = uuid.UUID(payload["reference"])
        except (ValueError, AttributeError, TypeError):
            raise CatalogueInvalid("Cart item unavailable.") from None
        payload["reference"] = str(reference)
    if action == "delivery":
        payload["pin"] = normalize_pin(payload["pin"])
    fingerprint = _request_hash(action, expected_revision, payload)
    lock_store()
    cart = ShopCart.objects.select_for_update().filter(
        store_id=SYNTHETIC_STORE_ID, session_binding=binding,
    ).first()
    if cart is None:
        if action != "add" or expected_revision != 0:
            raise CatalogueConflict("Cart changed. Reload and try again.")
        cart = ShopCart.objects.create(store_id=SYNTHETIC_STORE_ID, session_binding=binding)
    replay = ShopCartChange.objects.filter(cart=cart, operation_id=operation_id).first()
    if replay is not None:
        if replay.request_hash != fingerprint:
            raise CatalogueConflict("Cart operation differs from the original. Reload the page.")
        return replay
    if ShopReservation.objects.filter(cart=cart, state="active").exists():
        raise CatalogueConflict("Release your active hold before changing this cart.")
    if cart.revision != expected_revision:
        raise CatalogueConflict("Cart changed. Reload and try again.")
    lines = ShopCartLine.objects.filter(cart=cart)
    if action == "add":
        variant = public_variants().filter(product__slug=payload["slug"], sku=payload["sku"]).first()
        if variant is None:
            raise CatalogueInvalid("Choose a currently available variant.")
        line = lines.filter(variant=variant).first()
        quantity = payload["quantity"] + (line.quantity if line else 0)
        _bounded_quantity(quantity)
        if quantity > variant.available_quantity:
            raise CatalogueConflict("Requested quantity is not available.")
        if line:
            line.quantity = quantity
            line.save(update_fields=["quantity"])
        else:
            if lines.count() >= MAX_CART_LINES:
                raise CatalogueConflict("Cart item limit reached.")
            # A filtered queryset does not supply its filter as create defaults.
            lines.create(cart=cart, variant=variant, quantity=quantity)
    elif action in ("set", "remove"):
        line = lines.filter(reference=payload["reference"]).first()
        if line is None:
            raise CatalogueInvalid("Cart item unavailable.")
        if action == "remove":
            line.delete()
        else:
            variant = public_variants().filter(pk=line.variant_id).first()
            if variant is None or payload["quantity"] > variant.available_quantity:
                raise CatalogueConflict("Requested quantity is not available. Change or remove the item.")
            line.quantity = payload["quantity"]
            line.save(update_fields=["quantity"])
    else:
        cart.pin = payload["pin"]
    cart.revision += 1
    cart.save(update_fields=["revision", "pin"])
    return ShopCartChange.objects.create(cart=cart, operation_id=operation_id,
                                         request_hash=fingerprint, expected_revision=expected_revision,
                                         result_revision=cart.revision)


@transaction.atomic
def cart_snapshot(binding, *, at=None):
    """All lines read at one pricing instant under the same store lock.

    Report individual delivery terms; only a single shared effective rule
    can establish an illustrative cart charge. Different effective rules
    are blocked pending D04 composition, even if nominal values agree.
    Never create a quote, reserve stock or infer a tax policy. Availability
    subtracts every persisted active reservation; due holds remain committed
    until their guarded expiry transition executes.
    """
    if binding is not None:
        lock_store()
    cart = current_cart(binding)
    rows = list(ShopCartLine.objects.filter(cart=cart).order_by("variant_id")) if cart else []
    at = pricing_instant() if at is None else at
    variants = {v.pk: v for v in with_display_prices(public_variants().filter(
        pk__in=[row.variant_id for row in rows],
    ), at=at).select_related("product")}
    pin = cart.pin if cart else ""
    items = []
    subtotal = Decimal("0.00")
    stock_ok = bool(rows)
    terms = []
    for row in rows:
        variant = variants.get(row.variant_id)
        stock_error = ""
        delivery_message = "Enter a PIN to check this item."
        result = None
        amount = None
        if variant is None:
            stock_error = "Item is no longer available. Remove it from the cart."
            delivery_message = "Delivery unavailable for this item."
        else:
            amount = variant.effective_price * row.quantity
            subtotal += amount
            if variant.available_quantity < row.quantity:
                stock_error = "Requested quantity is not available. Change or remove this item."
            if pin:
                result = evaluate_delivery(variant.pk, pin)
                delivery_message = "Delivery available for this PIN." if result.eligible else "Delivery is not available for this PIN."
        stock_ok = stock_ok and not stock_error
        if result is not None and result.eligible:
            terms.append((result.rule_id, result.rule_revision, result.fee, result.eta_days))
        items.append({"reference": row.reference, "quantity": row.quantity, "variant": variant,
                      "amount": amount, "stock_error": stock_error, "delivery_message": delivery_message,
                      "delivery": result, "set_operation": uuid.uuid4(), "remove_operation": uuid.uuid4()})
    delivery_ok = bool(rows) and len(terms) == len(rows) and len(set(terms)) == 1
    if not rows:
        message = "Your cart is empty."
    elif not pin:
        message = "Enter a PIN to check every item."
    elif len(terms) != len(rows):
        message = "Delivery is unavailable for one or more items. Review the affected lines."
    elif not delivery_ok:
        message = "Delivery charge combination is not confirmed. Review the individual delivery terms."
    else:
        message = "Delivery available for all items under one synthetic rule."
    return {"cart_revision": cart.revision if cart else 0, "cart_operation": uuid.uuid4(),
            "priced_at": at, "items": items, "pin": pin, "subtotal": subtotal if all(v["variant"] for v in items) else None,
            "stock_ok": stock_ok, "delivery_ok": delivery_ok, "delivery_message": message,
            "delivery_fee": terms[0][2] if delivery_ok else None,
            "eta_days": terms[0][3] if delivery_ok else None}
