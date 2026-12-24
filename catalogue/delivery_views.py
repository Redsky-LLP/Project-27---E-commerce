import uuid

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.models import MerchantPermission

from .delivery_forms import DeliveryCreateForm, DeliveryTermsForm
from .delivery_services import authorize_delivery, save_delivery_rule
from .models import DeliveryRule, DeliveryRuleChange
from .services import CatalogueConflict, CatalogueInvalid


def _rules(actor):
    return DeliveryRule.objects.filter(store_id=actor.store_id).select_related("category", "product", "variant")


def _context(actor):
    return {
        "may_catalogue": actor.grants.filter(permission=MerchantPermission.CATALOGUE_VIEW).exists(),
    }


@never_cache
@require_safe
@login_required
def index(request):
    actor = authorize_delivery(request.user)
    rules = _rules(actor).order_by("pin", "scope", "pk")
    page = Paginator(rules, 25).get_page(request.GET.get("page"))
    return render(request, "catalogue/delivery_index.html", {**_context(actor), "page": page})


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def command(request, rule_id=None):
    actor = authorize_delivery(request.user)
    rule = get_object_or_404(_rules(actor), pk=rule_id) if rule_id is not None else None
    form_class = DeliveryTermsForm if rule is not None else DeliveryCreateForm
    error, status = None, 200
    if request.method == "POST":
        form = form_class(request.POST)
        allowed = set(form.fields) | {"csrfmiddlewaretoken"}
        if set(request.POST) - allowed or any(len(request.POST.getlist(k)) != 1 for k in request.POST) or request.FILES:
            error, status = "Unexpected rule fields.", 400
        elif not form.is_valid():
            error, status = "Correct the marked fields.", 400
        else:
            try:
                change = save_delivery_rule(request.user, rule_id=rule_id, **form.cleaned_data)
            except CatalogueInvalid as exc:
                error, status = str(exc), 400
            except CatalogueConflict as exc:
                error, status = str(exc), 409
            except IntegrityError:
                error, status = "Rule conflicts with stored records. Policy unchanged.", 409
            else:
                return redirect("merchant-delivery-history", rule_id=change.rule_id)
    else:
        initial = {"operation_id": uuid.uuid4(), "expected_revision": rule.revision if rule else 0}
        if rule is not None:
            initial.update(decision=rule.decision, fee=rule.fee, eta_days=rule.eta_days)
        form = form_class(initial=initial)
    return render(request, "catalogue/delivery_command.html", {
        **_context(actor), "rule": rule, "form": form, "error": error,
    }, status=status)


@never_cache
@require_safe
@login_required
def history(request, rule_id):
    actor = authorize_delivery(request.user)
    rule = get_object_or_404(_rules(actor), pk=rule_id)
    changes = DeliveryRuleChange.objects.filter(rule=rule, actor__store_id=actor.store_id).order_by("-result_revision")
    page = Paginator(changes, 25).get_page(request.GET.get("page"))
    return render(request, "catalogue/delivery_history.html", {
        **_context(actor), "rule": rule, "page": page,
    })
