from decimal import Decimal

from django import forms

from .models import AttributeKind, Category, Collection, MediaStatus, Product, SyntheticMediaKey


class EnvelopeForm(forms.Form):
    operation_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_revision = forms.IntegerField(
        min_value=0, max_value=2147483647, widget=forms.HiddenInput,
    )


class ScopedForm(EnvelopeForm):
    def __init__(self, *args, store_id, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field, (forms.ModelChoiceField, forms.ModelMultipleChoiceField)):
                field.queryset = field.queryset.model.objects.filter(store_id=store_id).order_by("pk")


def slug_field():
    return forms.RegexField(
        regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=100,
        help_text="Stable lowercase URL identifier, such as dining-chairs.",
    )


class CategoryEditForm(ScopedForm):
    name = forms.CharField(max_length=120)
    parent = forms.ModelChoiceField(queryset=Category.objects.none(), required=False)


class CategoryCreateForm(CategoryEditForm):
    slug = slug_field()


class CategoryDeleteForm(ScopedForm):
    confirm = forms.BooleanField(label="Confirm removal of this unreferenced category")


class CollectionEditForm(ScopedForm):
    name = forms.CharField(max_length=120)
    category = forms.ModelChoiceField(queryset=Category.objects.none(), required=False)


class CollectionCreateForm(CollectionEditForm):
    slug = slug_field()


class AttributeCreateForm(ScopedForm):
    code = forms.RegexField(regex=r"^[a-z][a-z0-9_]{0,47}$", max_length=48)
    label = forms.CharField(max_length=120)
    kind = forms.ChoiceField(choices=AttributeKind.choices)


class ProductEditForm(ScopedForm):
    title = forms.CharField(max_length=160)
    description = forms.CharField(max_length=2000, required=False, widget=forms.Textarea(attrs={"rows": 3}))
    category = forms.ModelChoiceField(queryset=Category.objects.none(), required=False)
    collections = forms.ModelMultipleChoiceField(queryset=Collection.objects.none(), required=False)
    attributes = forms.JSONField(
        required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text='Use configured attribute codes, for example {"material": "wood"}.',
    )


class ProductCreateForm(ProductEditForm):
    slug = slug_field()


class VariantEditForm(ScopedForm):
    sku = forms.RegexField(regex=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", max_length=64, strip=True)
    label = forms.CharField(max_length=120)
    attributes = forms.JSONField(
        required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text='Use configured attribute codes, for example {"size": "M"}.',
    )

    def clean_sku(self):
        return self.cleaned_data["sku"].upper()


class VariantCreateForm(VariantEditForm):
    product = forms.ModelChoiceField(queryset=Product.objects.none())



class VariantPriceForm(ScopedForm):
    regular_price = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    sale_price = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), required=False,
        label="Proposed sale price",
        help_text="Saving prices clears any sale window. Schedule a valid reduction separately.",
    )
    reason = forms.CharField(max_length=240)

    def clean(self):
        data = super().clean()
        regular = data.get("regular_price")
        sale = data.get("sale_price")
        if regular is not None and sale is not None and sale >= regular:
            self.add_error("sale_price", "Proposed sale price must be lower than regular price.")
        return data


def sale_datetime_field(label, help_text):
    return forms.DateTimeField(
        label=label, required=False,
        input_formats=["%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M:%S", attrs={"type": "datetime-local", "step": "1"},
        ),
        help_text=help_text,
    )


class VariantSaleScheduleForm(ScopedForm):
    sale_starts_at = sale_datetime_field(
        "Sale starts (IST)", "Local Asia/Kolkata time; inclusive start. Set both dates or leave both empty to disable.",
    )
    sale_ends_at = sale_datetime_field(
        "Sale ends (IST)", "Local Asia/Kolkata time; exclusive end. Must be after the start.",
    )
    reason = forms.CharField(max_length=240)

    def clean(self):
        data = super().clean()
        start, end = data.get("sale_starts_at"), data.get("sale_ends_at")
        if (start is None) != (end is None):
            self.add_error("sale_ends_at" if end is None else "sale_starts_at", "Provide both sale dates or neither.")
        elif start is not None and end <= start:
            self.add_error("sale_ends_at", "Sale end must be after the start.")
        return data


class MetadataForm(ScopedForm):
    seo_title = forms.CharField(max_length=160, required=False, label="Page title override",
                                 help_text="Leave blank to use the catalogue name or product title.")
    seo_description = forms.CharField(max_length=160, required=False, label="Page description override",
                                       widget=forms.Textarea(attrs={"rows": 2}),
                                       help_text="Leave blank to use the synthetic catalogue description default.")
    reason = forms.CharField(max_length=240)


class PublicSlugForm(ScopedForm):
    slug = slug_field()
    confirm = forms.BooleanField(label="Confirm reviewed synthetic URL change and former-slug redirect")
    reason = forms.CharField(max_length=240)


class PublicationForm(ScopedForm):
    confirm = forms.BooleanField(label="Confirm this publication state change")
    reason = forms.CharField(max_length=240)


class MediaCreateForm(ScopedForm):
    product = forms.ModelChoiceField(queryset=Product.objects.none())
    storage_key = forms.ChoiceField(choices=SyntheticMediaKey.choices)
    alt_text = forms.CharField(max_length=180)


class MediaEditForm(ScopedForm):
    storage_key = forms.ChoiceField(choices=SyntheticMediaKey.choices)
    alt_text = forms.CharField(max_length=180)
    status = forms.ChoiceField(choices=MediaStatus.choices)
