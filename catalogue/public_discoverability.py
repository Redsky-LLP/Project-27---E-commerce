"""Canonical public discovery: the same scope as browsing, never private URLs."""
from xml.etree import ElementTree

from django.urls import reverse

from .models import PublicSlugAlias
from .public_browse import PublicCategoryTree, public_collections
from .public_reads import SYNTHETIC_STORE_ID, public_products


SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
MAX_SITEMAP_URLS = 50000


def public_path(route, *args):
    return reverse("storefront:" + route, args=args)


def alias_target_id(namespace, slug):
    # Aliases have a single target FK; no user-supplied URL, external host
    # or redirect chain. The caller MUST recheck its usual public predicate.
    return PublicSlugAlias.objects.filter(
        store_id=SYNTHETIC_STORE_ID, namespace=namespace, slug=slug,
    ).values_list(namespace + "_id", flat=True).first()


def resolve_public_product(slug):
    products = public_products()
    product = products.filter(slug=slug).first()
    if product is not None:
        return product
    target = alias_target_id("product", slug)
    return products.filter(pk=target).first() if target is not None else None


def resolve_public_category(tree, slug):
    category = tree.by_slug.get(slug)
    if category is not None:
        return category
    return tree.nodes.get(alias_target_id("category", slug))


def page_metadata(request, store, context, canonical_path, status):
    if status != 200 or canonical_path is None:
        return {"robots": "noindex, nofollow"}
    record = context.get("product") or context.get("category")
    title = getattr(record, "seo_title", "") or context["page_title"]
    description = getattr(record, "seo_description", "")
    if not description:
        description = getattr(context.get("product"), "description", "")
    if not description.strip():
        description = f"Browse {context['page_title'].lower()} at {store}."
    return {
        "seo_title": title,
        "seo_description": " ".join(description.split())[:160],
        "canonical_url": request.build_absolute_uri(canonical_path),
        # Query, selection, and paginated views remain usable but are not
        # separate canonical discovery entries in this synthetic fallback.
        "robots": "noindex, follow" if request.GET else "index, follow",
    }


def sitemap_xml(request):
    """Generate only current canonical pages, with a bounded URL inventory.

    Return None instead of a silently incomplete sitemap above the bound.
    The same tree and product/collection selectors own all public routes.
    """
    paths = [public_path(route) for route in ("home", "categories", "collections", "products")]
    for category in sorted(PublicCategoryTree().nodes.values(), key=lambda row: row.slug):
        paths.append(public_path("category", category.slug))
    for route, queryset in (("collection", public_collections()), ("product", public_products())):
        remaining = MAX_SITEMAP_URLS - len(paths)
        if remaining < 0:
            return None
        slugs = list(queryset.order_by("slug").values_list("slug", flat=True)[:remaining + 1])
        if len(slugs) > remaining:
            return None
        paths.extend(public_path(route, slug) for slug in slugs)
    root = ElementTree.Element("urlset", xmlns=SITEMAP_NAMESPACE)
    for path in paths:
        url = ElementTree.SubElement(root, "url")
        ElementTree.SubElement(url, "loc").text = request.build_absolute_uri(path)
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
