from decimal import Decimal

from django import forms


class PreviewForm(forms.Form):
    operation_id = forms.UUIDField(widget=forms.HiddenInput)
    csv_file = forms.FileField(label="Synthetic variants CSV")


class CommitForm(forms.Form):
    operation_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_revision = forms.IntegerField(
        min_value=1, max_value=2147483647, widget=forms.HiddenInput,
    )
    fingerprint = forms.RegexField(regex=r"^[a-f0-9]{64}$", widget=forms.HiddenInput)
    confirm = forms.BooleanField(label="Commit the eligible rows only")


class RowForm(forms.Form):
    product_slug = forms.RegexField(regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=100, strip=True)
    sku = forms.RegexField(regex=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", max_length=64, strip=True)
    label = forms.CharField(max_length=120)
    attributes = forms.JSONField(required=False)
    regular_price = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), required=False,
    )
    sale_price = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), required=False,
    )
    stock_quantity = forms.RegexField(regex=r"^[0-9]{1,7}$", max_length=7, strip=True)

    def clean_sku(self):
        return self.cleaned_data["sku"].upper()

    def clean_stock_quantity(self):
        quantity = int(self.cleaned_data["stock_quantity"])
        if quantity > 1000000:
            raise forms.ValidationError("Opening quantity exceeds the synthetic limit.")
        return quantity

    def clean(self):
        data = super().clean()
        regular, sale = data.get("regular_price"), data.get("sale_price")
        if sale is not None and (regular is None or sale >= regular):
            self.add_error("sale_price", "Proposed sale requires a higher regular price.")
        return data
