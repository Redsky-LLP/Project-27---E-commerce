import uuid

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import GrantChangeForm
from .models import GrantChange, MerchantMembership, MerchantPermission, MerchantRole
from .services import (
    GrantConflict,
    InvalidGrant,
    active_membership,
    change_staff_grant,
    require_owner,
)


@never_cache
@require_safe
@login_required
def merchant_entry(request):
    try:
        member = active_membership(request.user)
    except PermissionDenied:
        return HttpResponseForbidden(
            "Merchant access is not granted.",
            content_type="text/plain; charset=utf-8",
        )
    return render(request, "accounts/merchant_entry.html", {
        "member": member,
        "grants": member.grants.order_by("permission"),
        "may_manage_roles": member.role == MerchantRole.OWNER,
        "may_view_stock": member.grants.filter(permission=MerchantPermission.STOCK_VIEW).exists(),
        "may_view_catalogue": member.grants.filter(
            permission=MerchantPermission.CATALOGUE_VIEW,
        ).exists(),
    })


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def merchant_roles(request):
    actor = require_owner(request.user)
    if request.method == "POST":
        form = GrantChangeForm(request.POST)
        if not form.is_valid():
            return HttpResponse("Invalid grant request.", status=400)
        data = form.cleaned_data
        try:
            change_staff_grant(
                request.user,
                target_id=data["target_id"],
                permission=data["permission"],
                enabled=data["action"] == "grant",
                expected_revision=data["expected_revision"],
                operation_id=data["operation_id"],
            )
        except InvalidGrant:
            return HttpResponse("Invalid grant request.", status=400)
        except GrantConflict:
            return HttpResponse(
                "Permission change conflicts with current state. Reload the roles page.",
                status=409,
            )
        return redirect("merchant-roles")

    staff = (
        MerchantMembership.objects.filter(
            store_id=actor.store_id, role=MerchantRole.STAFF,
            active=True, user__is_active=True,
        ).select_related("user").prefetch_related("grants").order_by("pk")
    )
    return render(request, "accounts/roles.html", {
        "rows": [{"member": member, "operation_id": uuid.uuid4()} for member in staff],
        "permissions": MerchantPermission.choices,
        "history": GrantChange.objects.filter(
            actor__store_id=actor.store_id, target__store_id=actor.store_id,
        ).select_related("actor__user", "target__user").order_by("-pk")[:20],
    })
