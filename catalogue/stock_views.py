import uuid

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.models import MerchantPermission

from .models import ProductState, ReservationMovement, StockLedger, Variant
from .services import CatalogueConflict, CatalogueInvalid
from .stock_forms import StockAdjustmentForm
from .stock_services import adjust_stock, authorize_stock


def _variants(member):
    return Variant.objects.filter(
        store_id=member.store_id, product__store_id=member.store_id,
    ).select_related("product")


@never_cache
@require_safe
@login_required
def index(request):
    member = authorize_stock(request.user)
    page = Paginator(_variants(member).order_by("sku", "pk"), 25).get_page(request.GET.get("page"))
    return render(request, "catalogue/stock_index.html", {
        "page": page, "may_adjust": member.grants.filter(permission=MerchantPermission.STOCK_ADJUST).exists(),
        "may_catalogue": member.grants.filter(permission=MerchantPermission.CATALOGUE_VIEW).exists(),
    })


@never_cache
@require_safe
@login_required
def history(request, variant_id):
    member = authorize_stock(request.user)
    variant = get_object_or_404(_variants(member), pk=variant_id)
    events = StockLedger.objects.filter(
        store_id=member.store_id, variant=variant, actor__store_id=member.store_id,
    ).select_related("actor__user").order_by("-result_revision")
    return render(request, "catalogue/stock_history.html", {
        "variant": variant, "page": Paginator(events, 25).get_page(request.GET.get("page")),
        "reservation_movements": ReservationMovement.objects.filter(
            line__variant=variant, line__reservation__cart__store_id=member.store_id,
        ).select_related("line__reservation").order_by("-pk")[:50],
        "may_adjust": variant.product.state != ProductState.ARCHIVED
        and member.grants.filter(permission=MerchantPermission.STOCK_ADJUST).exists(),
        "may_catalogue": member.grants.filter(permission=MerchantPermission.CATALOGUE_VIEW).exists(),
    })


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def adjust(request, variant_id):
    member = authorize_stock(request.user, adjust=True)
    variant = get_object_or_404(_variants(member), pk=variant_id)
    error, status = "", 200
    if request.method == "POST":
        form = StockAdjustmentForm(request.POST)
        if (
            set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"}
            or any(len(request.POST.getlist(key)) != 1 for key in form.fields)
            or request.FILES
        ):
            error, status = "Unexpected adjustment fields.", 400
        elif not form.is_valid():
            error, status = "Correct the marked fields.", 400
        else:
            try:
                adjust_stock(request.user, variant.pk, **form.cleaned_data)
            except CatalogueInvalid as exc:
                error, status = str(exc), 400
            except CatalogueConflict as exc:
                error, status = str(exc), 409
            except IntegrityError:
                error, status = "Stock data conflicts with stored records. Stock unchanged.", 409
            else:
                return redirect("merchant-stock-history", variant_id=variant.pk)
            variant.refresh_from_db()
    else:
        form = StockAdjustmentForm(initial={
            "operation_id": uuid.uuid4(), "expected_revision": variant.stock_revision,
        })
    return render(request, "catalogue/stock_adjust.html", {
        "variant": variant, "form": form, "error": error,
        "may_catalogue": member.grants.filter(permission=MerchantPermission.CATALOGUE_VIEW).exists(),
    }, status=status)
