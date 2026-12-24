"""Public specifications and one-unit P02 selection intent (not a cart/quote)."""
import re

from django.db.models import F

from .models import AttributeDefinition, AttributeKind
from .public_discoverability import resolve_public_product
from .public_pricing import with_display_prices
from .public_reads import SYNTHETIC_STORE_ID, public_variants
from .services import CatalogueInvalid, normalize_attributes


CART_INTENT_KEY = "p02_cart_intent"
SKU_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9._-]{0,63}")
SLUG_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def valid_sku(value):
    return isinstance(value, str) and len(value) <= 64 and SKU_PATTERN.fullmatch(value) is not None


def requested_sku(params):
    """Return a normalized, exact SKU or a generic selection error.

    An omitted/blank GET selection is not an error. The POST action separately
    requires one explicit SKU and never relies on a browser-selected default.
    """
    values = params.getlist("sku")
    if not values or values == [""]:
        return None, None
    if len(values) != 1 or not valid_sku(values[0]):
        return None, "Choose a valid variant for this product."
    return values[0], None


def _validated_attributes(values):
    # Reuse the accepted P01 typed attribute contract, not raw JSON or
    # unconfigured codes. If the record is inconsistent, omit its attributes.
    try:
        return normalize_attributes(SYNTHETIC_STORE_ID, values)
    except CatalogueInvalid:
        return {}


def _display_value(value):
    if type(value) is bool:
        return "Yes" if value else "No"
    return str(value)


def public_specifications(product, selected):
    """Show configured catalogue fields using labels, never internal IDs.

    The approved synthetic fallback uses a configured text code 'warranty'.
    Product and selected-variant warranty statements are shown separately;
    do not invent a term or precedence rule for actual merchant warranties.
    """
    product_attrs = _validated_attributes(product.attributes)
    variant_attrs = _validated_attributes(selected.attributes) if selected is not None else {}
    definitions = list(AttributeDefinition.objects.filter(
        store_id=SYNTHETIC_STORE_ID, code__in=set(product_attrs) | set(variant_attrs),
    ).order_by("label", "code"))
    product_specs, variant_specs, warranties = [], [], []
    for values, rows, scope in (
        (product_attrs, product_specs, "Product"),
        (variant_attrs, variant_specs, "Selected variant"),
    ):
        for definition in definitions:
            if definition.code not in values:
                continue
            value = values[definition.code]
            if definition.code == "warranty":
                if definition.kind == AttributeKind.TEXT:
                    warranties.append((scope, value))
            else:
                rows.append((definition.label, _display_value(value)))
    return {
        "product_specs": product_specs,
        "variant_specs": variant_specs,
        "warranties": warranties,
    }


def saved_selection(session):
    """Read back the same session's intent only if it is still public/in stock.

    Stored data is just a product slug, exact SKU, and one intended unit.
    Current publication, price and stock are re-read; there is no durable
    cart line, price snapshot, reservation, quote, order or checkout authority.
    """
    intent = session.get(CART_INTENT_KEY)
    if intent is None:
        return None, False
    if not isinstance(intent, dict) or set(intent) != {"product_slug", "sku", "quantity"}:
        return None, True
    slug, sku, quantity = intent["product_slug"], intent["sku"], intent["quantity"]
    if (not isinstance(slug, str) or len(slug) > 100 or not SLUG_PATTERN.fullmatch(slug)
            or not valid_sku(sku) or type(quantity) is not int or quantity != 1):
        return None, True
    product = resolve_public_product(slug)
    if product is None:
        return None, True
    selected = with_display_prices(public_variants().filter(
        product_id=product.pk, sku=sku, on_hand__gt=F("reserved"),
    )).select_related("product").first()
    return selected, selected is None
