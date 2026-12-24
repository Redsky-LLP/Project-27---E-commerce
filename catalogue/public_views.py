"""Public synthetic browsing and narrowly scoped cart intent; no merchant mutation."""
from django.core.paginator import Paginator
from django.db import transaction
from django.http import FileResponse, HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST, require_safe

from accounts.models import MerchantStore

from .cart_services import form_identity, session_binding
from .delivery_services import evaluate_delivery, normalize_pin
from .media import synthetic_image_path
from .public_browse import HOME_SECTION_SIZE, PAGE_SIZE, PublicCategoryTree, product_cards, public_collections, store_name
from .public_detail import CART_INTENT_KEY, public_specifications, requested_sku, saved_selection
from .public_discoverability import (
    page_metadata, public_path, resolve_public_category, resolve_public_product, sitemap_xml,
)
from .public_filters import StorefrontFilters
from .public_pricing import with_display_prices
from .public_reads import SYNTHETIC_STORE_ID, public_media, public_products, public_variants
from .services import CatalogueInvalid, MAX_VARIANTS_PER_PRODUCT


@never_cache
@require_safe
def product_image(request, product_slug, storage_key):
    # Resolve the association, not a bare storage key or raw database ID.
    # Perform the live publication check before opening any bytes. Responses
    # must not be cached across a subsequent withdrawal/archive operation.
    asset = public_media().filter(
        product__slug=product_slug, storage_key=storage_key,
    ).first()
    if asset is None:
        return HttpResponseNotFound("Not found.")
    path = synthetic_image_path(asset.storage_key)
    if path is None:
        return HttpResponseNotFound("Not found.")
    try:
        stream = path.open("rb")
    except OSError:
        return HttpResponseNotFound("Not found.")
    return FileResponse(stream, content_type="image/png", filename=asset.storage_key)


def _page(items, request, parameter="page"):
    # Fixed page size; only one bounded ASCII integer is accepted. Overflow
    # beyond the actual last page is clamped by Django's paginator.
    values = request.GET.getlist(parameter)
    raw = values[0] if len(values) == 1 else ""
    number = int(raw) if len(raw) <= 9 and raw.isascii() and raw.isdecimal() else 1
    return Paginator(items, PAGE_SIZE).get_page(max(1, number))


def _listing(request, products):
    filters = StorefrontFilters.from_params(request.GET)
    cards = filters.filter_cards(product_cards(products))
    return {
        "filter_form": filters,
        "filter_query": filters.query_string(),
        "page": _page(cards, request),
        "clear_url": request.path,
    }


def _render(request, template, context, *, status=200, canonical=None):
    status = 404 if context.get("not_found") else status
    if template == "product.html" and context.get("selected") is not None:
        context.update(form_identity(session_binding(request.session)))
    store = store_name()
    metadata = page_metadata(request, store, context, canonical, status)
    response = render(request, "storefront/" + template,
                      {"store_name": store, **context, **metadata}, status=status)
    if metadata["robots"].startswith("noindex"):
        response["X-Robots-Tag"] = metadata["robots"]
    return response


def _not_found(request):
    return _render(request, "not_found.html", {
        "page_title": "Not found", "not_found": True,
    })


@never_cache
@require_safe
def home(request):
    tree = PublicCategoryTree()
    return _render(request, "home.html", {
        "page_title": "Discover the catalogue",
        "categories": tree.children[None][:HOME_SECTION_SIZE],
        "collections": public_collections()[:HOME_SECTION_SIZE],
        "products": product_cards()[:HOME_SECTION_SIZE],
        "active_navigation": "home",
    }, canonical=public_path("home"))


@never_cache
@require_safe
def categories(request):
    tree = PublicCategoryTree()
    return _render(request, "directory.html", {
        "page_title": "Categories", "directory_kind": "category",
        "page": _page(tree.children[None], request), "active_navigation": "categories",
    }, canonical=public_path("categories"))


@never_cache
@require_safe
def collections(request):
    return _render(request, "directory.html", {
        "page_title": "Collections", "directory_kind": "collection",
        "page": _page(public_collections(), request), "active_navigation": "collections",
    }, canonical=public_path("collections"))


@never_cache
@require_safe
def category_detail(request, slug):
    tree = PublicCategoryTree()
    category = resolve_public_category(tree, slug)
    if category is None:
        return _not_found(request)
    if category.slug != slug:
        return redirect(public_path("category", category.slug))
    children = _page(tree.children[category.pk], request, "child_page")
    products = public_products().filter(category_id__in=tree.descendant_ids(category))
    return _render(request, "listing.html", {
        "page_title": category.name, "category": category, "category_path": tree.path_to(category),
        "child_page": children, **_listing(request, products),
        "active_navigation": "categories",
    }, canonical=public_path("category", category.slug))


@never_cache
@require_safe
def collection_detail(request, slug):
    collection = public_collections().filter(slug=slug).first()
    if collection is None:
        return _not_found(request)
    products = public_products().filter(collections=collection)
    return _render(request, "listing.html", {
        "page_title": collection.name, "collection": collection,
        **_listing(request, products), "active_navigation": "collections",
    }, canonical=public_path("collection", collection.slug))


@never_cache
@require_safe
def products(request):
    return _render(request, "listing.html", {
        "page_title": "All products", **_listing(request, public_products()),
        "active_navigation": "products",
    }, canonical=public_path("products"))


def _detail_context(product, sku, error=None):
    variants = list(with_display_prices(public_variants().filter(product=product)).order_by("sku")[:MAX_VARIANTS_PER_PRODUCT])
    selected = next((variant for variant in variants if variant.sku == sku), None)
    if sku and selected is None and not error:
        error = "Choose a valid variant for this product."
    tree = PublicCategoryTree()
    category = tree.nodes.get(product.category_id)
    return {
        "page_title": product.title, "product": product,
        "category_path": tree.path_to(category),
        "images": public_media().filter(product=product).order_by("pk"),
        "variants": variants, "selected": selected, "selection_error": error,
        **public_specifications(product, selected),
        "active_navigation": "products",
    }


@never_cache
@require_safe
def product_detail(request, slug):
    product = resolve_public_product(slug)
    if product is None:
        return _not_found(request)
    if product.slug != slug:
        # Do not forward query parameters or mutation requests. A temporary,
        # non-cacheable redirect rechecks publication on every future request.
        return redirect(public_path("product", product.slug))
    sku, error = requested_sku(request.GET)
    return _render(request, "product.html", _detail_context(product, sku, error),
                   canonical=public_path("product", product.slug))


def _delivery_feedback(context, message, *, eligible=False, fee=None, eta_days=None, invalid_pin=False):
    # Pass only customer-safe presentation values. Internal rule identities,
    # matched scopes, policy revisions and merchant audit data stay server-side.
    context["delivery_feedback"] = {
        "message": message, "eligible": eligible, "fee": fee,
        "eta_days": eta_days, "invalid_pin": invalid_pin,
    }


@never_cache
@require_POST
@csrf_protect
@transaction.atomic
def check_delivery(request, slug):
    """Advisory POST for exactly one currently published selected SKU.

    Acquire the same store lock as accepted catalogue/stock/rule mutations
    before reading any product context. Later cart/quote commands will
    re-evaluate delivery with authoritative quantities and price under their
    owning transaction. This request writes no session/cart/stock/policy data.
    """
    if MerchantStore.objects.select_for_update().filter(pk=SYNTHETIC_STORE_ID).first() is None:
        return _not_found(request)
    # Mutation-style POST paths are never resolved through former public aliases.
    product = public_products().filter(slug=slug).first()
    if product is None:
        return _not_found(request)
    sku, error = requested_sku(request.POST)
    if request.GET or request.FILES or set(request.POST) - {"sku", "pin", "csrfmiddlewaretoken"} or any(
        len(request.POST.getlist(key)) != 1 for key in request.POST
    ):
        error = "Submit only one selected SKU and one PIN code."
    elif sku is None and error is None:
        error = "Choose a variant before checking delivery."
    context = _detail_context(product, sku, error)
    if context["selection_error"] or context["selected"] is None:
        return _render(request, "product.html", context, status=400)
    selected = context["selected"]
    try:
        pin = normalize_pin(request.POST.get("pin"))
    except CatalogueInvalid:
        _delivery_feedback(context, "Enter exactly six PIN digits.", invalid_pin=True)
        return _render(request, "product.html", context, status=400)
    # Do not store a PIN in the session, redirect URL, price or cart data.
    # Re-display only a normalized valid PIN in the current no-store response.
    context["delivery_pin"] = pin
    if selected.available_quantity < 1:
        _delivery_feedback(context, "Delivery check unavailable: this variant is out of stock.")
        return _render(request, "product.html", context, status=409)
    result = evaluate_delivery(selected.pk, pin)
    if result.eligible:
        _delivery_feedback(context, "Delivery available for this PIN.", eligible=True,
                           fee=result.fee, eta_days=result.eta_days)
    else:
        # Both explicit deny and no match are customer-facing unsupported PINs.
        # Unresolved category conflict is not disclosed as an internal policy map.
        message = (
            "Delivery is not available for this PIN."
            if result.code in ("explicit_deny", "no_rule")
            else "Delivery could not be confirmed for this PIN."
        )
        _delivery_feedback(context, message)
    # No canonical metadata for POST result; _render marks it noindex/nofollow.
    return _render(request, "product.html", context)


@never_cache
@require_POST
@csrf_protect
def add_cart_intent(request, slug):
    """Accept exactly one current public SKU for one intended unit.

    This is an advisory P02 selection in the current session only. A stock
    check here cannot guarantee future availability; P03 owns the cart,
    authoritative reservation and repricing. No catalogue/stock mutation.
    """
    product = public_products().filter(slug=slug).first()
    if product is None:
        return _not_found(request)
    sku, error = requested_sku(request.POST)
    if set(request.POST) - {"sku", "csrfmiddlewaretoken"} or request.FILES:
        error = "Submit only the selected SKU for this preview."
    elif sku is None and error is None:
        error = "Choose a variant before adding it."
    context = _detail_context(product, sku, error)
    if context["selection_error"] or context["selected"] is None:
        return _render(request, "product.html", context, status=400)
    selected = context["selected"]
    if selected.available_quantity < 1:
        context["selection_error"] = "This variant is out of stock. Choose another variant."
        return _render(request, "product.html", context, status=409)
    # Repeated selection replaces the one intended line, never increments
    # quantity, reserves inventory, or trusts a client price.
    request.session[CART_INTENT_KEY] = {"product_slug": product.slug, "sku": selected.sku, "quantity": 1}
    return redirect("storefront:cart-intent")


@never_cache
@require_safe
def cart_intent(request):
    selected, stale = saved_selection(request.session)
    response = _render(request, "cart_intent.html", {
        "page_title": "Cart selection", "selected": selected, "stale": stale,
    })
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@never_cache
@require_safe
def sitemap(request):
    xml = sitemap_xml(request)
    if xml is None:
        return HttpResponse("Sitemap temporarily unavailable.", status=503, content_type="text/plain")
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")
