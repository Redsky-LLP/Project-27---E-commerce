"""P03 synthetic holds: one committed hold and one terminal release per line."""
import hashlib
import json
import re
import uuid
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .cart_services import lock_store, MAX_REVISION
from .models import (ReservationMovement, ShopCart, ShopReservation, ShopReservationCommand,
                     ShopReservationLine, Variant)
from .public_reads import SYNTHETIC_STORE_ID
from .quote_services import require_confirmed_quote
from .services import CatalogueConflict, CatalogueInvalid

HOLD_LIFETIME = timedelta(minutes=5)


def reservation_now():
    return timezone.now()


def _fingerprint(action, reference, version):
    payload = json.dumps([action, str(reference), version], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cart(binding):
    if not isinstance(binding, str) or not re.fullmatch("[0-9a-f]{64}", binding):
        raise CatalogueInvalid("Cart session unavailable. Reload the page.")
    lock_store()
    cart = ShopCart.objects.select_for_update().filter(
        store_id=SYNTHETIC_STORE_ID, session_binding=binding,
    ).first()
    if cart is None:
        raise CatalogueConflict("Cart unavailable.")
    return cart


def _locked_variants(variant_ids):
    # All paths hold the existing store lock first. Stable ascending PK order
    # coordinates multi-line holds/releases, stock adjustments and catalogue writes.
    ids = sorted(set(variant_ids))
    rows = list(Variant.objects.select_for_update().filter(
        store_id=SYNTHETIC_STORE_ID, product__store_id=SYNTHETIC_STORE_ID, pk__in=ids,
    ).order_by("pk"))
    if [row.pk for row in rows] != ids:
        raise CatalogueConflict("Reservation stock no longer matches the store.")
    return {row.pk: row for row in rows}


def _reconcile(variant):
    held = ShopReservationLine.objects.filter(
        variant=variant, reservation__state="active",
    ).aggregate(total=Sum("quantity"))["total"] or 0
    if held != variant.reserved:
        raise CatalogueConflict("Reservation balance requires reconciliation. No stock changed.")


def _move(line, variant, *, revision, delta, at):
    after = variant.reserved + delta
    if not 0 <= after <= variant.on_hand:
        raise CatalogueConflict("Requested quantity is not available.")
    ReservationMovement.objects.create(
        line=line, revision=revision, delta=delta, reserved_before=variant.reserved,
        reserved_after=after, recorded_at=at,
    )
    variant.reserved = after
    variant.save(update_fields=["reserved"])


def _finish(reservation, *, at, expiry_only=False):
    # Caller acquired store and reservation locks. A terminal replay changes nothing.
    if reservation.state != "active":
        return reservation
    if at < reservation.created_at:
        raise CatalogueConflict("Reservation time is not current.")
    if expiry_only and at < reservation.expires_at:
        raise CatalogueConflict("Reservation has not reached its expiry.")
    lines = list(ShopReservationLine.objects.filter(reservation=reservation).order_by("variant_id"))
    if not lines:
        raise CatalogueConflict("Reservation lines require reconciliation.")
    variants = _locked_variants(line.variant_id for line in lines)
    for variant in variants.values():
        _reconcile(variant)
    for line in lines:
        _move(line, variants[line.variant_id], revision=2, delta=-line.quantity, at=at)
    reservation.state = "expired" if at >= reservation.expires_at else "released"
    reservation.revision = 2
    reservation.ended_at = at
    reservation.save(update_fields=["state", "revision", "ended_at"])
    for variant in variants.values():
        _reconcile(variant)
    return reservation


@transaction.atomic
def reservation_command(binding, *, action, operation_id, reference, version):
    """Shopper reserve/release command, strictly bound to the owned cart."""
    if (action not in ("reserve", "release") or not isinstance(operation_id, uuid.UUID)
            or not isinstance(reference, uuid.UUID) or type(version) is not int
            or not 1 <= version <= MAX_REVISION):
        raise CatalogueInvalid("Invalid reservation command. Reload the cart.")
    cart = _cart(binding)
    fingerprint = _fingerprint(action, reference, version)
    replay = ShopReservationCommand.objects.filter(cart=cart, operation_id=operation_id).first()
    if replay is not None:
        if replay.request_hash != fingerprint:
            raise CatalogueConflict("Reservation operation differs from the original.")
        return replay
    if action == "reserve":
        if ShopReservation.objects.filter(cart=cart, state="active").exists():
            raise CatalogueConflict("Your cart already has a hold. Release it before changing the cart.")
        # This revalidates the actual latest confirmed quote, delivery and stock
        # inside the same transaction; opaque reference is never a bearer grant.
        at = reservation_now()
        owned, quote = require_confirmed_quote(binding, quote_version=version, quote_ref=reference, at=at)
        if owned.pk != cart.pk:
            raise CatalogueConflict("Quote unavailable.")
        if ShopReservation.objects.filter(quote=quote).exists():
            raise CatalogueConflict("This quote has already been used. Request a fresh quote.")
        # The snapshot has already been checked against current cart quantities.
        quantities = {line["variant_id"]: line["quantity"] for line in quote.lines}
        variants = _locked_variants(quantities)
        for key, qty in quantities.items():
            variant = variants[key]
            _reconcile(variant)
            if qty > variant.available_quantity:
                raise CatalogueConflict("Requested quantity is not available.")
        expires = min(at + HOLD_LIFETIME, quote.expires_at)
        if at < quote.confirmed_at or expires <= at:
            raise CatalogueConflict("Quote changed or expired. Request a fresh quote.")
        reservation = ShopReservation.objects.create(
            cart=cart, quote=quote, created_at=at, expires_at=expires,
        )
        for key in sorted(quantities):
            line = ShopReservationLine.objects.create(reservation=reservation, variant=variants[key],
                                                       quantity=quantities[key])
            _move(line, variants[key], revision=1, delta=line.quantity, at=at)
        for variant in variants.values():
            _reconcile(variant)
        outcome = "held"
    else:
        reservation = ShopReservation.objects.select_for_update().filter(cart=cart, reference=reference).first()
        if reservation is None:
            raise CatalogueConflict("Reservation unavailable.")
        if version != reservation.revision:
            # Identical command replay was handled above. No new stale mutation.
            raise CatalogueConflict("Reservation changed. Reload the cart.")
        reservation = _finish(reservation, at=reservation_now())
        outcome = reservation.state
    return ShopReservationCommand.objects.create(
        cart=cart, operation_id=operation_id, request_hash=fingerprint,
        reservation=reservation, outcome=outcome,
    )


@transaction.atomic
def expire_reservation(reference, *, expected_revision):
    """Internal expiry retry: no public HTTP route or client clock."""
    if not isinstance(reference, uuid.UUID) or type(expected_revision) is not int or expected_revision != 1:
        raise CatalogueInvalid("Invalid expiry identity or revision.")
    lock_store()
    reservation = ShopReservation.objects.select_for_update().filter(
        reference=reference, cart__store_id=SYNTHETIC_STORE_ID,
    ).first()
    if reservation is None:
        raise CatalogueConflict("Reservation unavailable.")
    return _finish(reservation, at=reservation_now(), expiry_only=True)


@transaction.atomic
def expire_due_reservations(*, limit=100):
    """Bounded deterministic worker; overlapping/repeated runs cannot release twice."""
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise CatalogueInvalid("Expiry batch limit must be between 1 and 1000.")
    lock_store()
    at = reservation_now()
    due = list(ShopReservation.objects.select_for_update().filter(
        cart__store_id=SYNTHETIC_STORE_ID, state="active", expires_at__lte=at,
    ).order_by("expires_at", "pk")[:limit])
    for reservation in due:
        _finish(reservation, at=at, expiry_only=True)
    return len(due)
