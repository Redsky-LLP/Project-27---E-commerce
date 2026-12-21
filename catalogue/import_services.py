"""Bounded, create-only P01 synthetic variant import. No implicit overwrites."""
import csv
import hashlib
import json
import re
import uuid
from collections import Counter

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import MerchantPermission, MerchantStore
from accounts.services import require_grant

from .import_forms import RowForm
from .models import ImportBatch, ImportBatchState, ImportRow, ImportRowState, Product, ProductState, Variant
from .services import CatalogueConflict, CatalogueInvalid, execute_catalogue, normalize_attributes
from .stock_services import apply_import_opening, authorize_stock

MAPPING_VERSION = "p01-variant-create-v1"
HEADER = ("product_slug", "sku", "label", "attributes", "regular_price", "sale_price", "stock_quantity")
MAX_CSV_BYTES = 256 * 1024
MAX_ROWS = 500
MAX_CELL_CHARS = 8192
SKU_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def authorize_import(user, *, commit=False, lock=False):
    member = require_grant(user, MerchantPermission.CATALOGUE_VIEW, lock=lock)
    require_grant(user, MerchantPermission.CATALOGUE_IMPORT, lock=lock)
    if commit:
        require_grant(user, MerchantPermission.CATALOGUE_EDIT, lock=lock)
    return member


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _cells(line):
    # The synthetic mapping is one physical line per record. Reject broken
    # quoting on that row, rather than accidentally combining adjacent records.
    return next(csv.reader([line], strict=True), [])


def _normalized_sku(value):
    value = value.strip()
    return value.upper() if SKU_PATTERN.fullmatch(value) else ""


def _validate_rows(store_id, raw):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_CSV_BYTES:
        raise CatalogueInvalid("Synthetic CSV must contain 1 to 262144 bytes.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CatalogueInvalid("CSV must be valid UTF-8.") from error
    if any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        raise CatalogueInvalid("CSV contains unsupported control characters.")
    lines = text.splitlines()
    if not lines or len(lines) < 2 or len(lines) > MAX_ROWS + 1:
        raise CatalogueInvalid("CSV must contain a header and 1 to 500 physical data rows.")
    try:
        header = _cells(lines[0])
    except csv.Error as error:
        raise CatalogueInvalid("Malformed CSV header.") from error
    if tuple(header) != HEADER:
        raise CatalogueInvalid("CSV header does not match the fixed synthetic mapping.")

    parsed = []
    for number, line in enumerate(lines[1:], start=2):
        error_list, values = [], []
        try:
            values = _cells(line)
        except csv.Error:
            error_list.append("Malformed CSV quoting; multiline fields are not supported.")
        sku = _normalized_sku(values[1]) if len(values) >= 2 else ""
        if not error_list and len(values) != len(HEADER):
            error_list.append("Expected exactly seven columns.")
        if any(len(value) > MAX_CELL_CHARS for value in values):
            error_list.append("A cell exceeds the synthetic size limit.")
        record = {
            "row_number": number, "sku": sku, "errors": error_list,
            "payload": {}, "requested_quantity": None,
        }
        if not error_list:
            form = RowForm(dict(zip(HEADER, values)))
            form.is_valid()
            data = form.cleaned_data
            record["requested_quantity"] = data.get("stock_quantity")
            for field, errors in form.errors.items():
                for error in errors:
                    error_list.append(f"{field}: {error}")
            attributes = {}
            if "attributes" in data:
                try:
                    attributes = normalize_attributes(store_id, data["attributes"])
                except CatalogueInvalid as error:
                    error_list.append(f"attributes: {error}")
            product = None
            if "product_slug" in data:
                product = Product.objects.filter(
                    store_id=store_id, slug=data["product_slug"],
                ).first()
                if product is None:
                    error_list.append("product_slug: Existing product not found.")
                elif product.state != ProductState.DRAFT:
                    error_list.append("product_slug: Product must be in draft.")
            if not error_list:
                regular, sale = data["regular_price"], data["sale_price"]
                record["payload"] = {
                    "product": product.pk, "product_revision": product.revision,
                    "product_slug": product.slug, "sku": data["sku"], "label": data["label"],
                    "attributes": attributes,
                    "regular_price": format(regular, ".2f") if regular is not None else "",
                    "sale_price": format(sale, ".2f") if sale is not None else "",
                    "stock_quantity": data["stock_quantity"],
                }
        parsed.append(record)

    # Reject every ambiguous occurrence, including a valid row whose normalized
    # SKU also appears on an invalid row. Never let row order choose a winner.
    sku_counts = Counter(row["sku"] for row in parsed if row["sku"])
    existing = set(Variant.objects.filter(
        store_id=store_id, sku__in=list(sku_counts),
    ).values_list("sku", flat=True))
    for row in parsed:
        if row["sku"] and sku_counts[row["sku"]] > 1:
            row["errors"].append("sku: Duplicate normalized SKU in this file; all occurrences rejected.")
        if row["sku"] in existing:
            row["errors"].append("sku: SKU already exists; existing data retained.")
        if row["errors"]:
            row["payload"] = {}
    return parsed


@transaction.atomic
def preview_import(user, operation_id, raw):
    actor = authorize_import(user, lock=True)
    if not isinstance(operation_id, uuid.UUID):
        raise CatalogueInvalid("Invalid preview operation identity.")
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_CSV_BYTES:
        raise CatalogueInvalid("Synthetic CSV must contain 1 to 262144 bytes.")
    file_hash = _digest(raw)
    fingerprint = _digest((MAPPING_VERSION + ":" + file_hash).encode("ascii"))
    MerchantStore.objects.select_for_update().get(pk=actor.store_id)
    prior = ImportBatch.objects.filter(actor=actor, store_id=actor.store_id, preview_key=operation_id).first()
    if prior is not None:
        if prior.fingerprint != fingerprint:
            raise CatalogueConflict("Preview operation identity was already used for different input.")
        return prior

    rows = _validate_rows(actor.store_id, raw)
    batch = ImportBatch.objects.create(
        store_id=actor.store_id, actor=actor, preview_key=operation_id,
        file_sha256=file_hash, mapping_version=MAPPING_VERSION, fingerprint=fingerprint,
    )
    ready = 0
    for row in rows:
        eligible = not row["errors"]
        ready += int(eligible)
        ImportRow.objects.create(
            batch=batch, **row, preview_eligible=eligible,
            state=ImportRowState.READY if eligible else ImportRowState.REJECTED,
        )
    batch.state = ImportBatchState.VALIDATED if ready else ImportBatchState.REJECTED
    batch.save(update_fields=["state"])
    return batch


def _command_payload(batch, row, action, revision, **fields):
    return {
        "operation_id": str(uuid.uuid5(batch.pk, f"{row.row_number}:{action}")),
        "expected_revision": str(revision),
        **fields,
    }


def _commit_row(user, batch, row):
    data = row.payload
    event = execute_catalogue(
        user, "variant.create", None, _command_payload(
            batch, row, "variant.create", 0, product=data["product"], sku=data["sku"],
            label=data["label"], attributes=json.dumps(data["attributes"], sort_keys=True),
        ),
    )
    if data["regular_price"]:
        execute_catalogue(
            user, "variant.price", event.target_id, _command_payload(
                batch, row, "variant.price", event.result_revision,
                regular_price=data["regular_price"], sale_price=data["sale_price"],
                reason=f"Synthetic CSV import {batch.pk} row {row.row_number}",
            ),
        )
    if row.requested_quantity:
        opening = apply_import_opening(user, row.pk, event.target_id)
        return event.target_id, opening.delta
    return event.target_id, 0


@transaction.atomic
def commit_import(user, batch_id, *, operation_id, expected_revision, fingerprint, confirm):
    actor = authorize_import(user, commit=True, lock=True)
    if (
        not isinstance(batch_id, uuid.UUID) or not isinstance(operation_id, uuid.UUID)
        or type(expected_revision) is not int or expected_revision < 1
        or not isinstance(fingerprint, str) or confirm is not True
    ):
        raise CatalogueInvalid("Invalid import commit identity or missing confirmation.")
    MerchantStore.objects.select_for_update().get(pk=actor.store_id)
    batch = ImportBatch.objects.select_for_update().filter(
        pk=batch_id, actor=actor, store_id=actor.store_id,
    ).first()
    if batch is None:
        raise PermissionDenied
    if batch.fingerprint != fingerprint:
        raise CatalogueConflict("Import fingerprint differs from the staged batch.")
    # Recheck all capabilities needed for the staged rows, including retries
    # after a staff grant is revoked. No subset of a denied batch mutates data.
    eligible = batch.rows.filter(preview_eligible=True)
    if any(row.payload.get("regular_price") for row in eligible):
        require_grant(user, MerchantPermission.CATALOGUE_PRICE, lock=True)
    if eligible.filter(requested_quantity__gt=0).exists():
        authorize_stock(user, adjust=True, lock=True)
    if batch.commit_key is not None:
        if batch.commit_key == operation_id and expected_revision == batch.revision - 1:
            return batch
        raise CatalogueConflict("The batch has already been finalized.")
    if ImportBatch.objects.filter(actor=actor, commit_key=operation_id).exists():
        raise CatalogueConflict("Commit operation identity was already used for another batch.")
    if batch.state != ImportBatchState.VALIDATED or batch.revision != expected_revision or batch.mapping_version != MAPPING_VERSION:
        raise CatalogueConflict("Import batch is not currently eligible for commit.")

    ready = list(batch.rows.filter(state=ImportRowState.READY).order_by("row_number"))

    products = {
        p.pk: p for p in Product.objects.filter(
            store_id=actor.store_id, pk__in={row.payload["product"] for row in ready},
        )
    }
    existing_skus = set(Variant.objects.filter(
        store_id=actor.store_id, sku__in=[row.sku for row in ready],
    ).values_list("sku", flat=True))
    # Evaluate the original product revision once, before any import-owned
    # variant or price operations bump that aggregate revision.
    conflicts = {}
    for row in ready:
        product = products.get(row.payload["product"])
        errors = []
        if (
            product is None or product.state != ProductState.DRAFT
            or product.revision != row.payload["product_revision"]
            or product.slug != row.payload["product_slug"]
        ):
            errors.append("product_slug: Product changed since preview; stage a new file.")
        if row.sku in existing_skus:
            errors.append("sku: SKU now exists; existing data retained.")
        if errors:
            conflicts[row.pk] = errors

    committed = 0
    for row in ready:
        errors = conflicts.get(row.pk)
        if not errors:
            try:
                # A conflicted row cannot leave a partially created variant or
                # a price change; unexpected failures roll back the whole batch.
                with transaction.atomic():
                    variant_id, quantity = _commit_row(user, batch, row)
            except (CatalogueInvalid, CatalogueConflict, IntegrityError):
                errors = ["Catalogue data changed or conflicts with the staged row; stage a new file."]
        if errors:
            row.state = ImportRowState.CONFLICT
            row.errors = [*row.errors, *errors]
        else:
            row.state = ImportRowState.COMMITTED
            row.variant_id = variant_id
            row.committed_quantity = quantity
            committed += 1
        row.save(update_fields=["state", "errors", "variant", "committed_quantity"])

    batch.state = ImportBatchState.COMMITTED if committed else ImportBatchState.REJECTED
    batch.revision += 1
    batch.commit_key = operation_id
    batch.finalized_at = timezone.now()
    batch.save(update_fields=["state", "revision", "commit_key", "finalized_at"])
    return batch
