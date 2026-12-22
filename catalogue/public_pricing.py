"""Single fixed-point display-price expression for published SKU reads.

P02 prices are advisory, not payable quotes. P03/P04 must re-evaluate the
server-owned price and revision when implementing the authoritative cart.
"""
from django.db.models import BooleanField, Case, DecimalField, F, Q, Value, When
from django.utils import timezone


def pricing_instant():
    return timezone.now()


def with_display_prices(variants, *, at=None):
    """Annotate one consistent instant: an active reduction is [start, end).

    Call with the public sellable SKU queryset. Recheck the amount, currency,
    revision and both dates even though accepted writes and DB constraints
    reject invalid input. A proposed, future, expired or invalid reduction
    falls back to the regular display amount without a sale indicator.
    """
    instant = pricing_instant() if at is None else at
    if timezone.is_naive(instant):
        raise ValueError("Pricing requires a timezone-aware instant.")
    active = Q(
        currency="INR", sellable=True, price_revision__gt=0,
        regular_price__gt=0, sale_price__gt=0, sale_price__lt=F("regular_price"),
        sale_starts_at__lte=instant, sale_ends_at__gt=instant,
        sale_starts_at__lt=F("sale_ends_at"),
    )
    return variants.annotate(
        sale_is_active=Case(
            When(active, then=Value(True)), default=Value(False), output_field=BooleanField(),
        ),
        effective_price=Case(
            When(active, then=F("sale_price")), default=F("regular_price"),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        ),
    )
