"""Bounded, read-only storefront filters. No merchant grant or write path."""
import re
from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Exists, F, OuterRef, Q

from .public_reads import public_variants


MAX_SEARCH_LENGTH = 100
PRICE_INPUT_LENGTH = 13
MAX_DISPLAY_PRICE = Decimal("9999999999.99")
FILTER_LIMITS = {
    "q": MAX_SEARCH_LENGTH,
    "min_price": PRICE_INPUT_LENGTH,
    "max_price": PRICE_INPUT_LENGTH,
    "availability": 16,
    "sort": 16,
}


class DisplayPriceField(forms.DecimalField):
    """Accept fixed-point INR input only, before Decimal conversion."""

    def to_python(self, value):
        if value not in self.empty_values and not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", value):
            raise ValidationError("Enter a non-negative INR amount with at most two decimal places.")
        return super().to_python(value)


def price_field(label):
    return DisplayPriceField(
        label=label, required=False, min_value=Decimal("0"), max_value=MAX_DISPLAY_PRICE,
        max_digits=12, decimal_places=2,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "maxlength": PRICE_INPUT_LENGTH}),
    )


class StorefrontFilters(forms.Form):
    q = forms.CharField(
        label="Search products", required=False, max_length=MAX_SEARCH_LENGTH,
        widget=forms.TextInput(attrs={"type": "search", "placeholder": "Product, description or SKU"}),
    )
    min_price = price_field("Minimum price (₹)")
    max_price = price_field("Maximum price (₹)")
    availability = forms.ChoiceField(label="Availability", required=False, choices=(
        ("", "Any availability"), ("in-stock", "In stock"), ("out-of-stock", "Out of stock"),
    ))
    sort = forms.ChoiceField(label="Sort by", required=False, choices=(
        ("name", "Name: A–Z"), ("price-asc", "Price: low to high"), ("price-desc", "Price: high to low"),
    ))

    @classmethod
    def from_params(cls, params):
        # Only known keys may affect the query. Reject duplicate known keys and
        # bound raw values before validation; oversized/control input is not
        # reflected in the response or passed to the database.
        values, rejected = {}, {}
        for key, limit in FILTER_LIMITS.items():
            items = params.getlist(key)
            if len(items) > 1:
                rejected[key] = "Supply this filter only once."
            elif items:
                raw = items[0]
                if len(raw) > limit or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
                    rejected[key] = f"Use at most {limit} characters with no control characters."
                else:
                    values[key] = raw.strip()
        form = cls(values)
        form.is_valid()
        for key, message in rejected.items():
            form.add_error(key, message)
        return form

    def clean(self):
        data = super().clean()
        low, high = data.get("min_price"), data.get("max_price")
        if low is not None and high is not None and low > high:
            self.add_error("max_price", "Maximum price must be at least the minimum price.")
        return data

    def query_string(self):
        """Serialize only validated, allowlisted values for local page links."""
        if not self.is_valid():
            return ""
        pairs = []
        for key in FILTER_LIMITS:
            value = self.cleaned_data.get(key)
            if value is None or value == "" or (key == "sort" and value == "name"):
                continue
            pairs.append((key, format(value, "f") if isinstance(value, Decimal) else value))
        return urlencode(pairs)

    def filter_cards(self, cards):
        if not self.is_valid():
            return cards.none()
        data = self.cleaned_data
        if data["q"]:
            match = data["q"]
            # No matching on draft/unpriced/unsellable variant attributes or
            # private metadata. EXISTS avoids multiplying product rows.
            sku_matches = public_variants().filter(product_id=OuterRef("pk")).filter(
                Q(sku__icontains=match) | Q(label__icontains=match),
            )
            cards = cards.filter(Q(title__icontains=match) | Q(description__icontains=match) | Q(Exists(sku_matches)))
        # Price ranges apply to the same effective starting price displayed on a card.
        # Availability is product-wide: at least one public variant with stock.
        # Exact selected SKU price/availability is checked by the detail/intent
        # checkpoint, not inferred from a listing.
        if data["min_price"] is not None:
            cards = cards.filter(card_price__gte=data["min_price"])
        if data["max_price"] is not None:
            cards = cards.filter(card_price__lte=data["max_price"])
        if data["availability"]:
            cards = cards.filter(card_in_stock=data["availability"] == "in-stock")
        if data["sort"] == "price-asc":
            return cards.order_by(F("card_price").asc(nulls_last=True), "title", "slug")
        if data["sort"] == "price-desc":
            return cards.order_by(F("card_price").desc(nulls_last=True), "title", "slug")
        return cards.order_by("title", "slug")
