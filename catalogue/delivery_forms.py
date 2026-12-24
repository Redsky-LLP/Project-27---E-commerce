from django import forms

from .delivery_services import MAX_ETA_DAYS, MAX_FEE, normalize_pin
from .models import DeliveryDecision, DeliveryScope
from .services import CatalogueInvalid, MAX_REVISION


class DeliveryTermsForm(forms.Form):
    operation_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_revision = forms.IntegerField(min_value=0, max_value=MAX_REVISION - 1, widget=forms.HiddenInput)
    decision = forms.ChoiceField(choices=DeliveryDecision.choices, label="Delivery result")
    fee = forms.DecimalField(
        required=False, min_value=0, max_value=MAX_FEE, max_digits=12, decimal_places=2,
        label="Synthetic charge (INR)", help_text="Required for Allow; leave blank for Deny.",
    )
    eta_days = forms.IntegerField(
        required=False, min_value=0, max_value=MAX_ETA_DAYS, label="Synthetic ETA (days)",
        help_text="Required for Allow; leave blank for Deny. Not a live delivery promise.",
    )
    reason = forms.CharField(max_length=240, widget=forms.Textarea(attrs={"rows": 3}), label="Change reason")

    def clean(self):
        data = super().clean()
        decision, fee, eta = data.get("decision"), data.get("fee"), data.get("eta_days")
        if decision == DeliveryDecision.ALLOW:
            if fee is None:
                self.add_error("fee", "Required for an allowed PIN.")
            if eta is None:
                self.add_error("eta_days", "Required for an allowed PIN.")
        if decision == DeliveryDecision.DENY:
            if fee is not None:
                self.add_error("fee", "Leave blank for a denied PIN.")
            if eta is not None:
                self.add_error("eta_days", "Leave blank for a denied PIN.")
        return data


class DeliveryCreateForm(DeliveryTermsForm):
    scope = forms.ChoiceField(choices=DeliveryScope.choices, label="Policy scope")
    target_reference = forms.CharField(
        max_length=100, required=False, label="Exact target reference",
        help_text="Blank for Store; category/product slug or exact variant SKU for other scopes.",
    )
    pin = forms.CharField(max_length=32, label="Six-digit PIN",
                          widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}))
    field_order = ["scope", "target_reference", "pin", "decision", "fee", "eta_days", "reason"]

    def clean_pin(self):
        try:
            return normalize_pin(self.cleaned_data["pin"])
        except CatalogueInvalid as exc:
            raise forms.ValidationError(str(exc)) from exc
