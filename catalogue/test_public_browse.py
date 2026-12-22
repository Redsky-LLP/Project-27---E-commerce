"""P02 browsable storefront: real P01-owned catalogue transitions and HTTP reads."""
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .models import CatalogueChange, Category, StockLedger
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, publish, revision_of, run
from .test_stock import post
from .tests import member_with_grants


def storefront(name, *args):
    return reverse("storefront:" + name, args=args)


class PublicBrowseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Fayis Synthetic Store")
        cls.owner = member_with_grants(cls.store, "browse-owner", MerchantRole.OWNER, (
            VIEW, EDIT, CATEGORY, PRICE, PUBLISH, MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST,
        ))

        def category(name, slug, parent=""):
            return run(cls.owner, "category.create", name=name, slug=slug, parent=parent).target_id

        def collection(name, slug):
            return run(cls.owner, "collection.create", name=name, slug=slug, category="").target_id

        cls.furniture = category("Furniture", "furniture")
        cls.chairs = category("Chairs", "chairs", cls.furniture)
        cls.seating = category("Seating", "seating", cls.furniture)
        cls.apparel = category("Apparel", "apparel")
        cls.hidden = category("Private branch", "private-branch")
        cls.range = collection("Everyday collection", "everyday")
        cls.hidden_collection = collection("Private range", "private-range")

        def add_product(title, slug, sku, category_id, collection_id, *, image, published=True):
            product_id = run(cls.owner, "product.create", title=title, slug=slug,
                             description="A synthetic product for the catalogue review.",
                             category=category_id, collections=[collection_id], attributes="{}").target_id
            variant_id = run(cls.owner, "variant.create", product=product_id, sku=sku,
                             label="Standard finish", attributes="{}").target_id
            run(cls.owner, "variant.price", variant_id, 1, regular_price="1200.00", sale_price="800.00",
                reason="Synthetic proposed offer (not active)")
            run(cls.owner, "media.create", product=product_id, storage_key=image, alt_text=title + " illustration")
            if published:
                publish(cls.owner, product_id)
            return product_id, variant_id

        cls.chair, chair_variant = add_product("Synthetic chair", "chair", "CHAIR-01", cls.chairs, cls.range, image="chair.png")
        post(cls.owner, chair_variant, 3)
        cls.alternate, _ = add_product("Synthetic chair", "alternate-chair", "CHAIR-02", cls.chairs, cls.range, image="chair.png")
        cls.shirt, _ = add_product("Synthetic shirt", "shirt", "SHIRT-01", cls.apparel, cls.range, image="shirt.png")
        cls.draft, _ = add_product("Private draft product", "private-product", "PRIVATE-01", cls.hidden,
                                   cls.hidden_collection, image="shirt.png", published=False)

    def test_home_has_store_brand_and_public_navigation_only(self):
        before = (CatalogueChange.objects.count(), StockLedger.objects.count())
        response = self.client.get(storefront("home"))
        for text in ("Fayis Synthetic Store", "Shop by category", "Collections", "Synthetic chair", "Synthetic shirt",
                     storefront("category", "furniture"), storefront("collection", "everyday"), storefront("product", "chair"),
                     storefront("product-image", "chair", "chair.png"), 'class="skip"', 'width=device-width'):
            self.assertContains(response, text)
        for text in ("Private draft product", "Private branch", "Private range", "private-product", "800.00"):
            self.assertNotContains(response, text)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual((CatalogueChange.objects.count(), StockLedger.objects.count()), before)

    def test_nested_category_navigation_and_draft_only_paths(self):
        directory = self.client.get(storefront("categories"))
        self.assertContains(directory, storefront("category", "furniture"))
        self.assertNotContains(directory, "Private branch")
        root = self.client.get(storefront("category", "furniture"))
        self.assertContains(root, storefront("category", "chairs"))
        self.assertContains(root, storefront("product", "chair"))
        self.assertNotContains(root, storefront("product", "shirt"))
        child = self.client.get(storefront("category", "chairs"))
        self.assertContains(child, storefront("category", "furniture"))
        self.assertContains(child, storefront("product", "chair"))
        for slug in ("private-branch", "seating", "missing"):
            denied = self.client.get(storefront("category", slug))
            self.assertEqual(denied.status_code, 404)
            self.assertNotContains(denied, "Private branch", status_code=404)

    def test_collection_list_and_detail_are_published_only(self):
        directory = self.client.get(storefront("collections"))
        self.assertContains(directory, storefront("collection", "everyday"))
        self.assertNotContains(directory, "Private range")
        response = self.client.get(storefront("collection", "everyday"))
        self.assertContains(response, storefront("product", "chair"))
        self.assertContains(response, storefront("product", "shirt"))
        self.assertNotContains(response, "Private draft product")
        self.assertEqual(self.client.get(storefront("collection", "private-range")).status_code, 404)

    def test_product_detail_reads_regular_price_and_does_not_expose_draft(self):
        response = self.client.get(storefront("product", "chair"))
        self.assertContains(response, "CHAIR-01")
        self.assertContains(response, "1200.00")
        self.assertContains(response, "In stock")
        self.assertContains(response, storefront("product-image", "chair", "chair.png"))
        self.assertNotContains(response, "800.00")
        self.assertContains(self.client.get(storefront("product", "shirt")), "Out of stock")
        self.assertEqual(self.client.get(storefront("product", "private-product")).status_code, 404)
        self.assertEqual(self.client.get(storefront("product", "unknown")).status_code, 404)
        self.client.force_login(self.owner.user)
        self.assertEqual(self.client.get(storefront("product", "private-product")).status_code, 404)
        publish(self.owner, self.chair, action="product.withdraw")
        self.assertEqual(self.client.get(storefront("product", "chair")).status_code, 404)
        self.assertNotContains(self.client.get(storefront("products")), storefront("product", "chair"))

    def test_reparent_updates_breadcrumbs_without_changing_product_or_category_links(self):
        category_link = storefront("category", "chairs")
        product_link = storefront("product", "chair")
        run(self.owner, "category.edit", self.chairs, revision_of(Category, self.chairs),
            name="Chairs", parent=self.seating)
        self.assertContains(self.client.get(storefront("category", "furniture")), storefront("category", "seating"))
        self.assertContains(self.client.get(storefront("category", "seating")), category_link)
        self.assertContains(self.client.get(category_link), product_link)
        response = self.client.get(product_link)
        self.assertContains(response, storefront("category", "seating"))
        self.assertContains(response, category_link)
        self.assertContains(response, "CHAIR-01")

    def test_product_pagination_uses_stable_title_slug_tiebreak(self):
        with patch("catalogue.public_views.PAGE_SIZE", 2):
            first = self.client.get(storefront("products"))
            second = self.client.get(storefront("products"), {"page": 2})
            self.assertEqual([item.slug for item in first.context["page"].object_list], ["alternate-chair", "chair"])
            self.assertEqual([item.slug for item in second.context["page"].object_list], ["shirt"])
            self.assertContains(first, "Page 1 of 2")
            self.assertContains(first, "?page=2")
            self.assertContains(second, "?page=1")

    def test_guest_storefront_is_read_only_including_direct_post(self):
        paths = [storefront("home"), storefront("categories"), storefront("collections"), storefront("products"),
                 storefront("product", "chair"), storefront("category", "furniture"), storefront("collection", "everyday")]
        before = (CatalogueChange.objects.count(), StockLedger.objects.count())
        for path in paths:
            self.assertEqual(self.client.post(path).status_code, 405)
            self.assertIn(Client(enforce_csrf_checks=True).post(path).status_code, (403, 405))
        self.assertEqual((CatalogueChange.objects.count(), StockLedger.objects.count()), before)


class PublicBrowseEmptyTests(TestCase):
    def test_empty_store_has_browseable_empty_states_without_legacy_preview_leak(self):
        # No merchant store or P01 published products exists in this test.
        for route in ("home", "products", "categories", "collections"):
            response = self.client.get(storefront(route))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Fayis Commerce")
            self.assertNotContains(response, "seed_demo")
        self.assertContains(self.client.get(storefront("products")), "No published products to show.")
        self.assertContains(self.client.get("/"), "No fixtures loaded.")
        self.assertContains(self.client.get("/"), storefront("home"))
