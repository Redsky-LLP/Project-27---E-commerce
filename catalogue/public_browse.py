"""Bounded storefront navigation and card reads over P01 catalogue records."""
from collections import defaultdict

from django.db.models import Exists, F, OuterRef, Subquery

from accounts.models import MerchantStore
from .models import Category, Collection
from .public_pricing import with_display_prices
from .public_reads import SYNTHETIC_STORE_ID, public_media, public_products, public_variants
from .services import MAX_CATEGORY_DEPTH, MAX_CATEGORY_NODES


HOME_SECTION_SIZE = 8
PAGE_SIZE = 12


def store_name():
    return MerchantStore.objects.filter(pk=SYNTHETIC_STORE_ID).values_list("name", flat=True).first() or "Fayis Commerce"


class PublicCategoryTree:
    """Visible branches are those leading to published products.

    Use established P01 traversal limits. A broken or cyclic path is omitted;
    no new category publication or merchant configuration policy is inferred.
    Product canonical identity is independent of category positioning.
    """
    def __init__(self):
        rows = list(Category.objects.filter(store_id=SYNTHETIC_STORE_ID).order_by("pk")[:MAX_CATEGORY_NODES + 1])
        by_id = {row.pk: row for row in rows}
        visible = set()
        if len(rows) <= MAX_CATEGORY_NODES:
            leaves = public_products().order_by().values_list("category_id", flat=True).distinct()
            for leaf in leaves:
                path = set()
                current = leaf
                while current is not None:
                    if current not in by_id or current in path or len(path) >= MAX_CATEGORY_DEPTH:
                        break
                    path.add(current)
                    current = by_id[current].parent_id
                if current is None:
                    visible.update(path)
        self.nodes = {key: row for key, row in by_id.items() if key in visible}
        self.by_slug = {row.slug: row for row in self.nodes.values()}
        self.children = defaultdict(list)
        for row in self.nodes.values():
            self.children[row.parent_id].append(row)
        for children in self.children.values():
            children.sort(key=lambda row: (row.name.casefold(), row.slug))

    def path_to(self, category):
        path = []
        while category is not None:
            path.append(category)
            category = self.nodes.get(category.parent_id)
        return list(reversed(path))

    def descendant_ids(self, category):
        ids = set()
        todo = [category]
        while todo:
            node = todo.pop()
            if node.pk in ids:
                continue
            ids.add(node.pk)
            todo.extend(self.children[node.pk])
        return ids


def public_collections():
    return Collection.objects.filter(store_id=SYNTHETIC_STORE_ID).filter(
        Exists(public_products().filter(collections=OuterRef("pk"))),
    ).order_by("name", "slug")


def product_cards(products=None):
    """Card display uses only public variants and associated ready media.

    The lowest effective price and its original price come from the same SKU
    with a stable SKU tiebreak, evaluated at one instant. This is a display
    amount, not a quote or reservation.
    """
    if products is None:
        products = public_products()
    variants = with_display_prices(public_variants().filter(product_id=OuterRef("pk")))
    starting = variants.order_by("effective_price", "sku")
    first_image = public_media().filter(product_id=OuterRef("pk")).order_by("pk")
    return products.annotate(
        card_price=Subquery(starting.values("effective_price")[:1]),
        card_regular_price=Subquery(starting.values("regular_price")[:1]),
        card_sale_active=Subquery(starting.values("sale_is_active")[:1]),
        card_in_stock=Exists(variants.filter(on_hand__gt=F("reserved"))),
        card_image_key=Subquery(first_image.values("storage_key")[:1]),
        card_image_alt=Subquery(first_image.values("alt_text")[:1]),
    ).order_by("title", "slug")
