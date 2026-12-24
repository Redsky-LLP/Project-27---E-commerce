"""Ledger-backed physical stock, protected against active P03 commitments."""
import uuid

from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.models import MerchantPermission, MerchantStore
from accounts.services import require_grant

from .models import (
    CatalogueChange, ImportBatchState, ImportRow, ImportRowState, ProductState,
    StockKind, StockLedger, Variant,
)
from .services import CatalogueConflict, CatalogueInvalid

MAX_STOCK = 1000000
MAX_REVISION = 2147483647


def authorize_stock(user, *, adjust=False, lock=False):
    actor = require_grant(user, MerchantPermission.STOCK_VIEW, lock=lock)
    if adjust:
        require_grant(user, MerchantPermission.STOCK_ADJUST, lock=lock)
    return actor


def _locked_variant(actor, variant_id):
    if type(variant_id) is not int or variant_id <= 0:
        raise CatalogueInvalid("Invalid variant identity.")
    # All catalogue, import and stock commands use membership -> store -> row.
    MerchantStore.objects.select_for_update().get(pk=actor.store_id)
    variant = Variant.objects.select_for_update(of=("self",)).select_related("product").filter(
        pk=variant_id, store_id=actor.store_id, product__store_id=actor.store_id,
    ).first()
    if variant is None:
        raise PermissionDenied
    return variant


def _post(actor, variant, *, operation_id, expected_revision, delta, reason,
          kind=StockKind.ADJUSTMENT, import_row=None):
    if (
        not isinstance(operation_id, uuid.UUID) or type(expected_revision) is not int
        or not 0 <= expected_revision <= MAX_REVISION or type(delta) is not int
        or delta == 0 or not -MAX_STOCK <= delta <= MAX_STOCK
        or not isinstance(reason, str) or not reason.strip() or len(reason.strip()) > 240
        or any(ord(char) < 32 for char in reason.strip())
    ):
        raise CatalogueInvalid("An integer nonzero adjustment, valid revision, operation identity and reason are required.")
    reason = reason.strip()
    previous = StockLedger.objects.filter(actor=actor, operation_id=operation_id).first()
    if previous is not None:
        if (
            previous.store_id != actor.store_id or previous.variant_id != variant.pk
            or previous.expected_revision != expected_revision or previous.delta != delta
            or previous.reason != reason or previous.kind != kind
            or previous.import_row_id != (import_row.pk if import_row else None)
        ):
            raise CatalogueConflict("Stock operation identity was already used with different input.")
        return previous

    if variant.product.state == ProductState.ARCHIVED:
        raise CatalogueConflict("Archived product stock is read-only in the P01 synthetic scope.")
    if variant.stock_revision != expected_revision or variant.stock_revision >= MAX_REVISION:
        raise CatalogueConflict("Stock revision changed or reached its limit. Reload stock.")
    quantity = variant.on_hand + delta
    if not 0 <= quantity <= MAX_STOCK:
        raise CatalogueConflict("Adjustment would exceed the permitted stock bounds. Stock unchanged.")

    if quantity < variant.reserved:
        raise CatalogueConflict("Adjustment would break active stock reservations. Stock unchanged.")

    event = StockLedger.objects.create(
        store_id=actor.store_id, actor=actor, variant=variant, operation_id=operation_id,
        kind=kind, import_row=import_row, delta=delta, reason=reason,
        quantity_before=variant.on_hand, quantity_after=quantity,
        expected_revision=expected_revision, result_revision=expected_revision + 1,
    )
    variant.on_hand = quantity
    variant.stock_revision = event.result_revision
    variant.save(update_fields=["on_hand", "stock_revision"])
    return event


@transaction.atomic
def adjust_stock(user, variant_id, *, operation_id, expected_revision, delta, reason):
    actor = authorize_stock(user, adjust=True, lock=True)
    variant = _locked_variant(actor, variant_id)
    return _post(actor, variant, operation_id=operation_id, expected_revision=expected_revision,
                 delta=delta, reason=reason)


@transaction.atomic
def apply_import_opening(user, row_id, variant_id):
    """Internal import operation; bind the opening to the actual staged creation."""
    actor = authorize_stock(user, adjust=True, lock=True)
    variant = _locked_variant(actor, variant_id)
    row = ImportRow.objects.select_for_update(of=("self",)).select_related("batch").filter(
        pk=row_id, batch__store_id=actor.store_id, batch__actor=actor,
        batch__state=ImportBatchState.VALIDATED, state=ImportRowState.READY, preview_eligible=True,
    ).first()
    if (
        row is None or not row.requested_quantity or row.payload.get("stock_quantity") != row.requested_quantity
        or row.sku != variant.sku or row.payload.get("product") != variant.product_id
        or variant.product.state != ProductState.DRAFT
    ):
        raise CatalogueConflict("Opening stock does not match an eligible staged row.")
    creation_key = uuid.uuid5(row.batch_id, f"{row.row_number}:variant.create")
    if not CatalogueChange.objects.filter(
        store_id=actor.store_id, actor=actor, operation_id=creation_key,
        action="variant.create", target_id=variant.pk,
    ).exists():
        raise CatalogueConflict("Opening stock is allowed only for the variant created by this row.")
    operation_id = uuid.uuid5(row.batch_id, f"{row.row_number}:stock.opening")
    if variant.on_hand != 0 and not StockLedger.objects.filter(
        actor=actor, operation_id=operation_id, import_row=row,
    ).exists():
        raise CatalogueConflict("Opening stock requires a new zero-balance variant.")
    return _post(
        actor, variant, operation_id=operation_id, expected_revision=0, delta=row.requested_quantity,
        reason=f"Synthetic CSV import {row.batch_id} row {row.row_number}",
        kind=StockKind.IMPORT_OPENING, import_row=row,
    )
