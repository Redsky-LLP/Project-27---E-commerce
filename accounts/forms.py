from django import forms

from .models import MerchantPermission


class GrantChangeForm(forms.Form):
    target_id = forms.IntegerField(min_value=1, max_value=9223372036854775807)
    expected_revision = forms.IntegerField(min_value=0, max_value=2147483647)
    operation_id = forms.UUIDField()
    permission = forms.ChoiceField(choices=MerchantPermission.choices)
    action = forms.ChoiceField(choices=[("grant", "Grant"), ("revoke", "Revoke")])
