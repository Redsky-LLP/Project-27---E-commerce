"""Session-bound cart HTTP boundary; all mutations are POST and CSRF guarded."""
import re
import uuid

from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST, require_safe

from .cart_services import change_cart, session_binding
from .quote_services import cart_quote_context, quote_command
from .reservation_services import reservation_command
from .public_views import _render
from .services import CatalogueConflict, CatalogueInvalid


def _parse(request, fields):
    allowed = set(fields) | {"operation_id", "revision"}
    if (request.GET or request.FILES or set(request.POST) - allowed - {"csrfmiddlewaretoken"}
            or not allowed.issubset(request.POST)
            or any(len(request.POST.getlist(key)) != 1 for key in request.POST)):
        raise CatalogueInvalid("Invalid cart submission. Reload the page.")
    data = {key: request.POST[key] for key in allowed}
    revision = data.pop("revision")
    op = data.pop("operation_id")
    if not re.fullmatch("[0-9]{1,10}", revision) or len(op) != 36:
        raise CatalogueInvalid("Invalid cart command. Reload the page.")
    try:
        data["operation_id"] = uuid.UUID(op)
    except ValueError:
        raise CatalogueInvalid("Invalid cart command. Reload the page.") from None
    data["expected_revision"] = int(revision)
    if "quantity" in data:
        if not re.fullmatch("[0-9]{1,2}", data["quantity"]):
            raise CatalogueInvalid("Enter a quantity from 1 to 99.")
        data["quantity"] = int(data["quantity"])
    if "reference" in data and len(data["reference"]) != 36:
        raise CatalogueInvalid("Cart item unavailable.")
    return data


def _cart_page(request, *, error=None, status=200):
    try:
        data = cart_quote_context(session_binding(request.session))
    except CatalogueConflict:
        data = {"items": [], "delivery_message": "Store unavailable."}
        status = 409
    return _render(request, "cart.html", {
        "page_title": "Your cart", "active_navigation": "cart", "cart_error": error, **data,
    }, status=status)


@never_cache
@require_safe
def cart(request):
    return _cart_page(request)


@never_cache
@require_POST
@csrf_protect
def add(request, slug):
    try:
        data = _parse(request, {"sku", "quantity"})
        binding = session_binding(request.session, create=True)
        change_cart(binding, action="add", slug=slug, **data)
    except CatalogueInvalid as exc:
        return _cart_page(request, error=str(exc), status=400)
    except CatalogueConflict as exc:
        return _cart_page(request, error=str(exc), status=409)
    return redirect("storefront:cart")


@never_cache
@require_POST
@csrf_protect
def change(request):
    try:
        actions = {"set": {"reference", "quantity"}, "remove": {"reference"}, "delivery": {"pin"}}
        action = request.POST.get("action")
        if action not in actions:
            raise CatalogueInvalid("Invalid cart command.")
        data = _parse(request, actions[action] | {"action"})
        change_cart(session_binding(request.session), **data)
    except CatalogueInvalid as exc:
        return _cart_page(request, error=str(exc), status=400)
    except CatalogueConflict as exc:
        return _cart_page(request, error=str(exc), status=409)
    return redirect("storefront:cart")


@never_cache
@require_POST
@csrf_protect
def quote(request):
    try:
        data = _parse(request, {"action", "quote_version", "quote_ref"})
        version = data["quote_version"]
        reference = data["quote_ref"]
        if not re.fullmatch("[0-9]{1,10}", version) or (reference and len(reference) != 36):
            raise CatalogueInvalid("Invalid quote command. Reload the cart.")
        data["quote_version"] = int(version)
        try:
            data["quote_ref"] = uuid.UUID(reference) if reference else None
        except ValueError:
            raise CatalogueInvalid("Invalid quote reference. Reload the cart.") from None
        receipt = quote_command(session_binding(request.session), **data)
    except CatalogueInvalid as exc:
        return _cart_page(request, error=str(exc), status=400)
    except CatalogueConflict as exc:
        return _cart_page(request, error=str(exc), status=409)
    if receipt.outcome == "requote":
        return _cart_page(request, error="Price, availability, delivery or quote expiry changed. Review and explicitly confirm the new quote.", status=409)
    return redirect("storefront:cart")


@never_cache
@require_POST
@csrf_protect
def reservation(request):
    try:
        data = _parse(request, {"action", "reference"})
        # Revision targets the confirmed quote for reserve, the hold for release.
        version = data.pop("expected_revision")
        try:
            reference = uuid.UUID(data.pop("reference"))
        except ValueError:
            raise CatalogueInvalid("Invalid reservation reference.") from None
        reservation_command(session_binding(request.session), reference=reference, version=version, **data)
    except CatalogueInvalid as exc:
        return _cart_page(request, error=str(exc), status=400)
    except CatalogueConflict as exc:
        return _cart_page(request, error=str(exc), status=409)
    return redirect("storefront:cart")
