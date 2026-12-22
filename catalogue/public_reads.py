"""P02 storefront read boundaries over the accepted P01 catalogue.

All public queries are server-scoped to the isolated, synthetic single store.
These helpers are read-only; publication, pricing and stock writes remain in
existing merchant services. They are not cart, quote or reservation checks.
"""
from .models import MediaStatus, Product, ProductMedia, ProductState, SyntheticMediaKey, Variant


# MerchantStore has a PostgreSQL check constraint requiring id=1. Never derive
# store context for public reads from query parameters or merchant sessions.
SYNTHETIC_STORE_ID = 1


def public_products():
    """Canonical direct/list product publication predicate.

    P01 publication requires a category. The accepted category model does not
    have a visibility flag; a later navigation helper must use only branches
    leading to published products, without changing product identity.
    """
    return Product.objects.filter(
        store_id=SYNTHETIC_STORE_ID,
        state=ProductState.PUBLISHED,
        category__store_id=SYNTHETIC_STORE_ID,
    )


def public_variants():
    """Sellable, priced variants belonging to a currently public product.

    Keep sold-out variants visible for the required unavailable state. On-hand
    is the P01 balance (no holds exist); no availability promise or mutation.
    Effective active-sale display is supplied by the shared public pricing annotation.
    """
    return Variant.objects.filter(
        store_id=SYNTHETIC_STORE_ID,
        product_id__in=public_products().values("pk"),
        sellable=True,
        currency="INR",
        regular_price__gt=0,
        price_revision__gt=0,
    )


def public_media():
    """Only ready, allowlisted media linked to a currently published product.

    A storage key alone never establishes public access. Retired and draft
    assets are not exposed. The separate merchant image endpoint remains
    authenticated and grant-scoped.
    """
    return ProductMedia.objects.filter(
        store_id=SYNTHETIC_STORE_ID,
        product_id__in=public_products().values("pk"),
        status=MediaStatus.READY,
        media_type="image/png",
        storage_key__in=SyntheticMediaKey.values,
    )
