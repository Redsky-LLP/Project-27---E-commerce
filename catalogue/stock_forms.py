from django import forms

from .stock_services import MAX_REVISION, MAX_STOCK


class StockAdjustmentForm(forms.Form):
    operation_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_revision = forms.IntegerField(min_value=0, max_value=MAX_REVISION, widget=forms.HiddenInput)
    delta = forms.IntegerField(
        min_value=-MAX_STOCK, max_value=MAX_STOCK, label="Quantity change",
        help_text="Enter a positive number to add stock or a negative number to remove stock.",
    )
    reason = forms.CharField(max_length=240, label="Reason", widget=forms.Textarea(attrs={"rows": 3}))

    def clean_delta(self):
        delta = self.cleaned_data["delta"]
        if delta == 0:
            raise forms.ValidationError("Enter a nonzero quantity change.")
        return delta
