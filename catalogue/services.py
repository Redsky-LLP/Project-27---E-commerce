"""P01 synthetic catalogue commands. All writes use one store-scoped owner service."""
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models.deletion import ProtectedError

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from accounts.services import require_grant

from . import forms
from .media import synthetic_image_path
from .models import (
    AttributeDefinition, AttributeKind, CatalogueChange, Category, Collection, DeliveryRule,
    MediaStatus, Product, ProductMedia, ProductState, PublicSlugAlias, Variant,
)

MAX_CATEGORY_DEPTH = 32
MAX_CATEGORY_NODES = 10000
MAX_REVISION = 2147483647
MAX_VARIANTS_PER_PRODUCT = 500


class CatalogueInvalid(ValueError):
    def __init__(self, message, form=None):
        super().__init__(message)
        self.form = form


class CatalogueConflict(Exception):
    pass


@dataclass(frozen=True)
class Command:
    model: type
    form: type
    permission: str
    label: str


CATEGORY = MerchantPermission.CATEGORY_MANAGE
EDIT = MerchantPermission.CATALOGUE_EDIT
PRICE = MerchantPermission.CATALOGUE_PRICE
PUBLISH = MerchantPermission.CATALOGUE_PUBLISH
COMMANDS = {
    "category.create": Command(Category, forms.CategoryCreateForm, CATEGORY, "Create category"),
    "category.edit": Command(Category, forms.CategoryEditForm, CATEGORY, "Edit or move category"),
    "category.metadata": Command(Category, forms.MetadataForm, CATEGORY, "Edit category page metadata"),
    "category.slug": Command(Category, forms.PublicSlugForm, CATEGORY, "Change synthetic public category URL"),
    "category.delete": Command(Category, forms.CategoryDeleteForm, CATEGORY, "Remove category"),
    "collection.create": Command(Collection, forms.CollectionCreateForm, EDIT, "Create collection"),
    "collection.edit": Command(Collection, forms.CollectionEditForm, EDIT, "Edit collection"),
    "attribute.create": Command(AttributeDefinition, forms.AttributeCreateForm, EDIT, "Create attribute"),
    "product.create": Command(Product, forms.ProductCreateForm, EDIT, "Create draft product"),
    "product.edit": Command(Product, forms.ProductEditForm, EDIT, "Edit draft product"),
    "product.metadata": Command(Product, forms.MetadataForm, EDIT, "Edit draft product page metadata"),
    "product.slug": Command(Product, forms.PublicSlugForm, PUBLISH, "Change synthetic public product URL"),
    "variant.create": Command(Variant, forms.VariantCreateForm, EDIT, "Create draft variant"),
    "variant.edit": Command(Variant, forms.VariantEditForm, EDIT, "Edit draft variant"),
    "variant.price": Command(Variant, forms.VariantPriceForm, PRICE, "Set variant price"),
    "variant.sale_schedule": Command(Variant, forms.VariantSaleScheduleForm, PRICE, "Schedule or disable proposed sale"),
    "product.publish": Command(Product, forms.PublicationForm, PUBLISH, "Publish product"),
    "product.withdraw": Command(Product, forms.PublicationForm, PUBLISH, "Return product to draft"),
    "product.archive": Command(Product, forms.PublicationForm, PUBLISH, "Archive product"),
    "media.create": Command(ProductMedia, forms.MediaCreateForm, EDIT, "Attach synthetic image"),
    "media.edit": Command(ProductMedia, forms.MediaEditForm, EDIT, "Edit image or retire it"),
}


def authorize_command(user, action, *, lock=False):
    if action not in COMMANDS:
        raise PermissionDenied
    member = require_grant(user, MerchantPermission.CATALOGUE_VIEW, lock=lock)
    require_grant(user, COMMANDS[action].permission, lock=lock)
    # D03 synthetic-only: no staff slug-change permission is inferred.
    if action.endswith(".slug") and member.role != MerchantRole.OWNER:
        raise PermissionDenied
    return member


def _target(store_id, command, target_id):
    target = command.model.objects.filter(store_id=store_id, pk=target_id).first()
    if target is None:
        raise CatalogueInvalid("The requested catalogue record is unavailable.")
    return target


def _money(value):
    return format(value, ".2f") if value is not None else None


def _parent_revision(obj):
    return Product.objects.values_list("revision", flat=True).get(pk=obj.product_id)


def _variant_state(variant):
    return {
        "id": variant.pk, "sku": variant.sku, "revision": variant.revision,
        "sellable": variant.sellable, "currency": variant.currency,
        "regular_price": _money(variant.regular_price),
        "sale_price": _money(variant.sale_price), "price_revision": variant.price_revision,
        "sale_starts_at": variant.sale_starts_at.isoformat() if variant.sale_starts_at is not None else None,
        "sale_ends_at": variant.sale_ends_at.isoformat() if variant.sale_ends_at is not None else None,
    }


def _media_state(asset):
    return {
        "id": asset.pk, "storage_key": asset.storage_key, "alt_text": asset.alt_text,
        "media_type": asset.media_type, "status": asset.status, "revision": asset.revision,
    }


def _snapshot(obj):
    common = {"id": obj.pk, "revision": obj.revision}
    if isinstance(obj, Category):
        return {**common, "name": obj.name, "slug": obj.slug, "parent": obj.parent_id,
                "seo_title": obj.seo_title, "seo_description": obj.seo_description}
    if isinstance(obj, Collection):
        return {**common, "name": obj.name, "slug": obj.slug, "category": obj.category_id}
    if isinstance(obj, AttributeDefinition):
        return {**common, "code": obj.code, "label": obj.label, "kind": obj.kind}
    if isinstance(obj, Product):
        return {
            **common, "title": obj.title, "slug": obj.slug, "description": obj.description,
            "seo_title": obj.seo_title, "seo_description": obj.seo_description,
            "category": obj.category_id, "collections": sorted(obj.collections.values_list("pk", flat=True)),
            "attributes": obj.attributes, "state": obj.state,
            "variants": [_variant_state(v) for v in obj.variants.order_by("pk")],
            "media": [_media_state(m) for m in obj.media.order_by("pk")],
        }
    if isinstance(obj, Variant):
        return {
            **_variant_state(obj), "product": obj.product_id, "label": obj.label,
            "attributes": obj.attributes, "product_revision": _parent_revision(obj),
        }
    if isinstance(obj, ProductMedia):
        return {**_media_state(obj), "product": obj.product_id, "product_revision": _parent_revision(obj)}
    raise TypeError("Unsupported catalogue record.")


def command_form(store_id, action, target_id, data=None):
    command = COMMANDS[action]
    initial = {"operation_id": uuid.uuid4(), "expected_revision": 0}
    if target_id is not None:
        obj = _target(store_id, command, target_id)
        initial.update(_snapshot(obj))
        if action == "variant.sale_schedule":
            # DatetimeField prepares aware initial values in the configured
            # local zone; audit snapshots remain ISO timestamps.
            initial.update(sale_starts_at=obj.sale_starts_at, sale_ends_at=obj.sale_ends_at)
        initial["expected_revision"] = obj.revision
    return command.form(data, store_id=store_id, initial=initial)


def _fingerprint(action, target_id, revision, form):
    fields = set(form.fields) - {"operation_id", "expected_revision"}
    unexpected = set(form.data) - set(form.fields) - {"csrfmiddlewaretoken"}
    if unexpected:
        raise CatalogueInvalid("Unexpected catalogue input.")
    payload = {}
    for key in sorted(set(form.fields)):
        if hasattr(form.data, "getlist"):
            values = form.data.getlist(key)
        else:
            value = form.data.get(key, "")
            values = list(value) if isinstance(value, (list, tuple)) else [value]
        multiple = key == "collections"
        if not multiple and len(values) > 1:
            raise CatalogueInvalid("Repeated scalar catalogue input.")
        if any(len(str(value)) > 8192 for value in values) or len(values) > 100:
            raise CatalogueInvalid("Catalogue input exceeds the synthetic limit.")
        if key in fields:
            payload[key] = sorted(str(value) for value in values) if multiple else [str(value) for value in values]
    encoded = json.dumps(
        [action, target_id, revision, payload], sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def normalize_attributes(store_id, values):
    if values is None:
        return {}
    if not isinstance(values, dict) or len(values) > 32:
        raise CatalogueInvalid("Attributes must be an object with at most 32 configured codes.")
    if any(not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", key) for key in values):
        raise CatalogueInvalid("An attribute code is invalid.")
    definitions = {
        item.code: item.kind
        for item in AttributeDefinition.objects.filter(store_id=store_id, code__in=values)
    }
    result = {}
    for key, value in values.items():
        kind = definitions.get(key)
        if kind == AttributeKind.TEXT and isinstance(value, str) and 0 < len(value.strip()) <= 128:
            result[key] = value.strip()
        elif kind == AttributeKind.INTEGER and type(value) is int and -1000000000 <= value <= 1000000000:
            result[key] = value
        elif kind == AttributeKind.BOOLEAN and type(value) is bool:
            result[key] = value
        elif kind == AttributeKind.DECIMAL and isinstance(value, str) and re.fullmatch(
            r"-?[0-9]{1,8}(?:\.[0-9]{1,4})?", value,
        ):
            amount = Decimal(value)
            result[key] = format(amount.normalize(), "f") if amount else "0"
        else:
            raise CatalogueInvalid(f"Unknown or invalid value for attribute '{key}'.")
    return result


def _validate_tree(store_id, target_id, parent_id):
    # All catalogue mutations lock the same store row first. A concurrent move
    # can therefore only validate against the already-committed preceding tree.
    rows = list(Category.objects.filter(store_id=store_id).values_list("pk", "parent_id")[:MAX_CATEGORY_NODES + 1])
    if len(rows) + (target_id is None) > MAX_CATEGORY_NODES:
        raise CatalogueInvalid("Category tree exceeds the synthetic traversal limit.")
    tree = dict(rows)
    tree[target_id if target_id is not None else 0] = parent_id
    for node in tree:
        seen = set()
        current = node
        while current is not None:
            if current in seen:
                raise CatalogueInvalid("Category move would create a cycle.")
            if current not in tree or len(seen) >= MAX_CATEGORY_DEPTH:
                raise CatalogueInvalid("Category hierarchy exceeds the allowed depth or has an invalid parent.")
            seen.add(current)
            current = tree[current]


def _check_unique(model, store_id, obj, **values):
    if model.objects.filter(store_id=store_id, **values).exclude(pk=obj.pk).exists():
        field = next(iter(values))
        raise CatalogueInvalid("SKU already exists." if field == "sku" else f"This {field} is already in use.")
    if model in (Product, Category) and "slug" in values:
        namespace = "product" if model is Product else "category"
        if PublicSlugAlias.objects.filter(store_id=store_id, namespace=namespace, slug=values["slug"]).exists():
            raise CatalogueInvalid("This slug is already in use.")


def _bump_revision(obj):
    if obj.revision >= MAX_REVISION:
        raise CatalogueConflict("Record revision limit reached.")
    obj.revision += 1


def _draft_product(obj):
    if obj.state != ProductState.DRAFT:
        raise CatalogueConflict("Return the product to draft before changing its catalogue details.")


def _bump_parent(obj):
    # The store row is already locked; invalidate publication forms whenever
    # a variant, its price or an image changes underneath the product.
    product = Product.objects.get(pk=obj.product_id, store_id=obj.store_id)
    _bump_revision(product)
    product.save(update_fields=["revision"])


def _change_publication(store_id, product, action, data):
    if not data["confirm"]:
        raise CatalogueInvalid("Explicit publication confirmation is required.")
    variants = list(
        Variant.objects.select_for_update().filter(store_id=store_id, product=product).order_by("pk")[
            :MAX_VARIANTS_PER_PRODUCT + 1
        ]
    )
    if len(variants) > MAX_VARIANTS_PER_PRODUCT:
        raise CatalogueConflict("Product exceeds the synthetic variant limit.")
    if action == "product.publish":
        _draft_product(product)
        if not product.title.strip() or not product.description.strip() or product.category_id is None:
            raise CatalogueInvalid("Publication requires a title, description and category.")
        if not variants or any(
            v.sellable or v.regular_price is None or v.regular_price <= 0 or v.price_revision < 1
            for v in variants
        ):
            raise CatalogueInvalid("Publication requires at least one variant and a valid regular price for every variant.")
        images = ProductMedia.objects.filter(
            store_id=store_id, product=product, status=MediaStatus.READY,
        )
        if not images.exists() or any(
            not image.alt_text.strip() or synthetic_image_path(image.storage_key) is None for image in images
        ):
            raise CatalogueInvalid("Publication requires ready synthetic image media and alternative text.")
        state, sellable = ProductState.PUBLISHED, True
    else:
        if product.state != ProductState.PUBLISHED:
            raise CatalogueConflict("Only a published product can be withdrawn or archived in P01.")
        state = ProductState.DRAFT if action == "product.withdraw" else ProductState.ARCHIVED
        sellable = False
    _bump_revision(product)
    for variant in variants:
        if variant.sellable != sellable:
            _bump_revision(variant)
            variant.sellable = sellable
            variant.save(update_fields=["sellable", "revision"])
    product.state = state
    product.save(update_fields=["state", "revision"])
    return product


def _change_public_slug(store_id, target, data):
    # Same store lock and revision/replay envelope as every catalogue command.
    # Only a currently public record can establish a former public URL.
    from .public_browse import PublicCategoryTree
    from .public_reads import SYNTHETIC_STORE_ID, public_products

    if not data["confirm"]:
        raise CatalogueInvalid("Explicit synthetic URL-change confirmation is required.")
    if store_id != SYNTHETIC_STORE_ID:
        raise CatalogueInvalid("The requested catalogue record is unavailable.")
    if isinstance(target, Product):
        namespace, model = "product", Product
        visible = public_products().filter(pk=target.pk).exists()
    else:
        namespace, model = "category", Category
        visible = target.pk in PublicCategoryTree().nodes
    if not visible:
        raise CatalogueInvalid("Only currently public records can establish former public URLs.")
    slug = data["slug"]
    if slug == target.slug:
        raise CatalogueInvalid("Enter a different URL identifier.")
    _check_unique(model, store_id, target, slug=slug)
    _bump_revision(target)
    PublicSlugAlias.objects.create(
        store_id=store_id, namespace=namespace, slug=target.slug, **{namespace: target},
    )
    target.slug = slug
    target.save(update_fields=["slug", "revision"])
    return target


def _apply(store_id, action, target, data):
    command = COMMANDS[action]
    if action.endswith(".delete"):
        if not data["confirm"]:
            raise CatalogueInvalid("Removal requires confirmation.")
        try:
            target.delete()
        except ProtectedError as error:
            if PublicSlugAlias.objects.filter(store_id=store_id, category_id=target.pk).exists():
                raise CatalogueConflict("Category cannot be removed while former public URLs reference it.") from error
            if DeliveryRule.objects.filter(store_id=store_id, category_id=target.pk).exists():
                raise CatalogueConflict("Category cannot be removed while delivery rules reference it.") from error
            raise CatalogueConflict("Category cannot be removed while children, products or collections reference it.") from error
        return None

    if action in ("product.publish", "product.withdraw", "product.archive"):
        return _change_publication(store_id, target, action, data)

    if action.endswith(".slug"):
        return _change_public_slug(store_id, target, data)
    if action.endswith(".metadata"):
        if isinstance(target, Product):
            _draft_product(target)
        target.seo_title, target.seo_description = data["seo_title"], data["seo_description"]
        _bump_revision(target)
        target.save(update_fields=["seo_title", "seo_description", "revision"])
        return target

    obj = target if target is not None else command.model(store_id=store_id)
    if isinstance(obj, Category):
        parent = data["parent"]
        _validate_tree(store_id, obj.pk, parent.pk if parent else None)
        obj.name, obj.parent = data["name"], parent
    elif isinstance(obj, Collection):
        obj.name, obj.category = data["name"], data["category"]
    elif isinstance(obj, AttributeDefinition):
        obj.code, obj.label, obj.kind = data["code"], data["label"], data["kind"]
        _check_unique(AttributeDefinition, store_id, obj, code=obj.code)
    elif isinstance(obj, Product):
        _draft_product(obj)
        obj.title, obj.description = data["title"], data["description"]
        obj.category = data["category"]
        obj.attributes = normalize_attributes(store_id, data["attributes"])
    elif isinstance(obj, Variant):
        if target is None:
            obj.product = data["product"]
            if obj.product.variants.count() >= MAX_VARIANTS_PER_PRODUCT:
                raise CatalogueInvalid("Product exceeds the synthetic variant limit.")
        _draft_product(obj.product)
        if obj.sellable:
            raise CatalogueConflict("Withdraw the sellable variant before editing it.")
        if action in ("variant.price", "variant.sale_schedule"):
            if obj.price_revision >= MAX_REVISION:
                raise CatalogueConflict("Price revision limit reached.")
            if action == "variant.price":
                obj.regular_price, obj.sale_price = data["regular_price"], data["sale_price"]
                # Keep P01 price payload/fingerprint unchanged. A fresh price
                # correction never silently carries an old sale authorization.
                obj.sale_starts_at = obj.sale_ends_at = None
            else:
                start, end = data["sale_starts_at"], data["sale_ends_at"]
                if obj.price_revision < 1 or obj.regular_price is None or obj.regular_price <= 0:
                    raise CatalogueInvalid("Set a valid regular price before scheduling a sale.")
                if start is not None and (obj.sale_price is None or not 0 < obj.sale_price < obj.regular_price):
                    raise CatalogueInvalid("Set a valid lower proposed sale price before scheduling a sale.")
                obj.sale_starts_at, obj.sale_ends_at = start, end
            obj.price_revision += 1
        else:
            if (obj.price_revision or obj.stock_revision) and data["sku"] != obj.sku:
                raise CatalogueConflict("A priced or stocked SKU must keep its identity. Create a new draft variant.")
            obj.sku, obj.label = data["sku"], data["label"]
            obj.attributes = normalize_attributes(store_id, data["attributes"])
            _check_unique(Variant, store_id, obj, sku=obj.sku)
    elif isinstance(obj, ProductMedia):
        if target is None:
            obj.product = data["product"]
        _draft_product(obj.product)
        obj.storage_key, obj.alt_text = data["storage_key"], data["alt_text"]
        if target is not None:
            obj.status = data["status"]
        if synthetic_image_path(obj.storage_key) is None:
            raise CatalogueInvalid("Selected synthetic image is unavailable.")
        if ProductMedia.objects.filter(
            store_id=store_id, product=obj.product, storage_key=obj.storage_key,
        ).exclude(pk=obj.pk).exists():
            raise CatalogueInvalid("This image is already linked to the product.")
    if target is None and "slug" in data:
        obj.slug = data["slug"]
        _check_unique(command.model, store_id, obj, slug=obj.slug)
    if target is not None:
        _bump_revision(obj)
    obj.save()
    if isinstance(obj, Product):
        obj.collections.set(data["collections"])
    elif isinstance(obj, (Variant, ProductMedia)):
        _bump_parent(obj)
    return obj


@transaction.atomic
def execute_catalogue(user, action, target_id, data):
    actor = authorize_command(user, action, lock=True)
    command = COMMANDS[action]
    create = action.endswith(".create")
    if create != (target_id is None):
        raise CatalogueInvalid("Invalid catalogue target.")
    if target_id is not None and (type(target_id) is not int or not 1 <= target_id <= 9223372036854775807):
        raise CatalogueInvalid("Invalid catalogue target.")

    # Single-store write lock serializes tree changes and other catalogue commands.
    MerchantStore.objects.select_for_update().get(pk=actor.store_id)
    envelope = forms.EnvelopeForm(data)
    if not envelope.is_valid():
        raise CatalogueInvalid("Missing or invalid operation identity or revision.")
    operation_id = envelope.cleaned_data["operation_id"]
    revision = envelope.cleaned_data["expected_revision"]
    form = command.form(data, store_id=actor.store_id)
    fingerprint = _fingerprint(action, target_id, revision, form)
    earlier = CatalogueChange.objects.filter(
        store_id=actor.store_id, actor=actor, operation_id=operation_id,
    ).first()
    if earlier:
        if earlier.fingerprint != fingerprint:
            raise CatalogueConflict("Operation identity was already used for different input.")
        return earlier

    target = None if create else _target(actor.store_id, command, target_id)
    if revision != (target.revision if target else 0):
        raise CatalogueConflict("Catalogue record changed. Reload before retrying.")
    if not form.is_valid():
        raise CatalogueInvalid("Correct the marked fields.", form=form)
    before = _snapshot(target) if target else {}
    result = _apply(actor.store_id, action, target, form.cleaned_data)
    after = _snapshot(result) if result else {}
    return CatalogueChange.objects.create(
        store_id=actor.store_id, actor=actor, operation_id=operation_id,
        action=action, fingerprint=fingerprint, target_id=result.pk if result else target_id,
        expected_revision=revision, result_revision=result.revision if result else revision,
        before=before, after=after, reason=form.cleaned_data.get("reason", ""),
    )
