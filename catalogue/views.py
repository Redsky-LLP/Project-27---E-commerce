from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Prefetch
from django.db import IntegrityError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.models import MerchantPermission, MerchantRole
from accounts.services import require_grant

from .media import synthetic_image_path
from .models import (
    AttributeDefinition, CatalogueChange, Category, Collection, MediaStatus,
    Product, ProductMedia, Variant,
)
from .services import (
    COMMANDS, CatalogueConflict, CatalogueInvalid, authorize_command, command_form,
    execute_catalogue,
)

SECTIONS = {
    "products": ("Products", Product, "product", ("category",)),
    "variants": ("Variants", Variant, "variant", ("product",)),
    "categories": ("Categories", Category, "category", ("parent",)),
    "collections": ("Collections", Collection, "collection", ("category",)),
    "attributes": ("Attributes", AttributeDefinition, "attribute", ()),
    "media": ("Images", ProductMedia, "media", ("product",)),
}


@never_cache
@require_safe
@login_required
def index(request):
    member = require_grant(request.user, MerchantPermission.CATALOGUE_VIEW)
    section = request.GET.get("section", "products")
    if section not in SECTIONS:
        raise Http404
    title, model, suffix, joins = SECTIONS[section]
    grants = set(member.grants.values_list("permission", flat=True))
    items = model.objects.filter(store_id=member.store_id).order_by("pk")
    if joins:
        items = items.select_related(*joins)
    if section == "products":
        items = items.prefetch_related(Prefetch(
            "media", queryset=ProductMedia.objects.filter(
                store_id=member.store_id, status=MediaStatus.READY,
            ).order_by("pk"), to_attr="ready_images",
        ))
    page = Paginator(items, 25).get_page(request.GET.get("page"))
    commands = {
        action.rsplit(".", 1)[1]: action
        for action, spec in COMMANDS.items()
        if action.startswith(suffix + ".") and spec.permission in grants
        and (not action.endswith(".slug") or member.role == MerchantRole.OWNER)
    }
    return render(request, "catalogue/index.html", {
        "sections": [(key, value[0]) for key, value in SECTIONS.items()],
        "section": section, "title": title, "page": page, "commands": commands,
        "may_import": MerchantPermission.CATALOGUE_IMPORT in grants,
        "may_stock": MerchantPermission.STOCK_VIEW in grants,
    })


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def command(request, action, target_id=None):
    if action not in COMMANDS or action.endswith(".create") != (target_id is None):
        raise Http404
    actor = authorize_command(request.user, action)
    if request.method != "POST":
        try:
            form = command_form(actor.store_id, action, target_id)
        except CatalogueInvalid as error:
            raise Http404 from error
        return render(request, "catalogue/command.html", {
            "form": form, "title": COMMANDS[action].label,
        })

    try:
        event = execute_catalogue(request.user, action, target_id, request.POST)
    except CatalogueInvalid as error:
        form = error.form or COMMANDS[action].form(request.POST, store_id=actor.store_id)
        return render(request, "catalogue/command.html", {
            "form": form, "title": COMMANDS[action].label, "error": str(error),
        }, status=400)
    except CatalogueConflict as error:
        return render(request, "catalogue/conflict.html", {"error": str(error)}, status=409)
    except IntegrityError:
        return HttpResponse("Catalogue data conflicts with stored records. Reload and retry.", status=409)
    return redirect("merchant-catalogue-result", operation_id=event.operation_id)


@never_cache
@require_safe
@login_required
def result(request, operation_id):
    member = require_grant(request.user, MerchantPermission.CATALOGUE_VIEW)
    event = get_object_or_404(
        CatalogueChange.objects.filter(store_id=member.store_id, actor=member),
        operation_id=operation_id,
    )
    authorize_command(request.user, event.action)
    return render(request, "catalogue/result.html", {
        "event": event, "title": COMMANDS[event.action].label,
    })



@never_cache
@require_safe
@login_required
def image(request, media_id):
    member = require_grant(request.user, MerchantPermission.CATALOGUE_VIEW)
    asset = get_object_or_404(
        ProductMedia, pk=media_id, store_id=member.store_id,
        product__store_id=member.store_id, status=MediaStatus.READY,
    )
    path = synthetic_image_path(asset.storage_key)
    if path is None:
        raise Http404
    try:
        stream = path.open("rb")
    except OSError as error:
        raise Http404 from error
    return FileResponse(stream, content_type="image/png", filename=asset.storage_key)
