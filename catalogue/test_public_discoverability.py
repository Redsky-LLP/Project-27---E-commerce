"""BR-032 and integrated GC-02-02: actual catalogue commands and public reads."""
from datetime import timedelta
from unittest.mock import patch
from xml.etree import ElementTree

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .models import CatalogueChange, Category, Product, ProductMedia, PublicSlugAlias, StockLedger, Variant
from .public_discoverability import SITEMAP_NAMESPACE
from .services import CatalogueConflict, CatalogueInvalid, execute_catalogue
from .test_public_browse import storefront
from .test_public_pricing import AT, END, schedule
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, publish, revision_of, run
from .test_stock import post
from .tests import member_with_grants, payload


class PublicDiscoverabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic discovery store")
        cls.owner = member_with_grants(cls.store, "discovery-owner", MerchantRole.OWNER, (
            VIEW, EDIT, CATEGORY, PRICE, PUBLISH, MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST,
        ))
        cls.staff = member_with_grants(cls.store, "discovery-staff", permissions=(VIEW, EDIT, CATEGORY, PUBLISH))
        cls.limited_owner = member_with_grants(cls.store, "discovery-reader", MerchantRole.OWNER, (VIEW,))

        def category(name, slug, parent=""):
            return run(cls.owner, "category.create", name=name, slug=slug, parent=parent).target_id

        cls.furniture = category("Furniture", "furniture")
        cls.chairs = category("Chairs", "chairs", cls.furniture)
        cls.seating = category("Seating", "seating", cls.furniture)
        cls.apparel = category("Apparel", "apparel")
        cls.private_category = category("Private branch", "private-branch")
        cls.collection = run(cls.owner, "collection.create", name="Everyday", slug="everyday", category="").target_id
        cls.private_collection = run(cls.owner, "collection.create", name="Private range", slug="private-range", category="").target_id

        def product(title, slug, category_id, sku, *, collection=None, sale=False):
            product_id = run(cls.owner, "product.create", title=title, slug=slug,
                             description='Synthetic description with "details" & care.',
                             category=category_id, collections=[collection or cls.collection], attributes="{}").target_id
            variant = run(cls.owner, "variant.create", product=product_id, sku=sku, label="Finish", attributes="{}").target_id
            run(cls.owner, "variant.price", variant, 1, regular_price="2400.00",
                sale_price="1800.00" if sale else "", reason="Synthetic regular/proposed price")
            if sale:
                schedule(cls.owner, variant)
            run(cls.owner, "media.create", product=product_id, storage_key="chair.png", alt_text=title)
            return product_id, variant

        cls.chair, cls.sale = product("Synthetic chair", "chair", cls.chairs, "CHAIR-SALE", sale=True)
        cls.regular = run(cls.owner, "variant.create", product=cls.chair, sku="CHAIR-REGULAR",
                          label="Regular finish", attributes="{}").target_id
        run(cls.owner, "variant.price", cls.regular, 1, regular_price="2100.00", sale_price="", reason="Regular SKU")
        publish(cls.owner, cls.chair)
        post(cls.owner, cls.sale, 3)
        post(cls.owner, cls.regular, 2)
        cls.shirt, _ = product("Synthetic shirt", "shirt", cls.apparel, "SHIRT-01")
        publish(cls.owner, cls.shirt)
        cls.draft, _ = product("Private draft", "private-draft", cls.private_category, "DRAFT-01",
                               collection=cls.private_collection)
        cls.archived, _ = product("Private archive", "private-archive", cls.private_category, "ARCHIVE-01",
                                  collection=cls.private_collection)
        publish(cls.owner, cls.archived)
        publish(cls.owner, cls.archived, action="product.archive")

    def rename(self, namespace, pk, slug, *, member=None):
        model = Product if namespace == "product" else Category
        return run(member or self.owner, namespace + ".slug", pk, revision_of(model, pk),
                   slug=slug, confirm="on", reason="Reviewed synthetic former URL")

    def sitemap_locations(self):
        response = self.client.get(reverse("storefront-sitemap"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("application/xml"))
        self.assertIn("no-store", response["Cache-Control"])
        root = ElementTree.fromstring(response.content)
        self.assertEqual(root.tag, f"{{{SITEMAP_NAMESPACE}}}urlset")
        locs = [element.text for element in root.findall(f".//{{{SITEMAP_NAMESPACE}}}loc")]
        self.assertEqual(len(set(locs)), len(locs))
        return locs

    def assert_canonical(self, response, path):
        self.assertContains(response, f'<link rel="canonical" href="http://testserver{path}">', html=True)

    def test_product_and_category_default_metadata_is_escaped_and_canonical(self):
        route = storefront("product", "chair")
        response = self.client.get(route)
        self.assertContains(response, "<title>Synthetic chair | Synthetic discovery store</title>", html=True)
        self.assertContains(response, '<meta name="description" content="Synthetic description with &quot;details&quot; &amp; care.">')
        self.assert_canonical(response, route)
        self.assertContains(response, '<meta name="robots" content="index, follow">', html=True)
        category = storefront("category", "chairs")
        response = self.client.get(category)
        self.assertContains(response, "<title>Chairs | Synthetic discovery store</title>", html=True)
        self.assertContains(response, '<meta name="description" content="Browse chairs at Synthetic discovery store.">', html=True)
        self.assert_canonical(response, category)

    def test_metadata_override_uses_separate_guarded_commands_and_defaults(self):
        with self.assertRaises(CatalogueConflict):
            run(self.owner, "product.metadata", self.chair, revision_of(Product, self.chair),
                seo_title="Custom title", seo_description="Custom description", reason="Synthetic")
        publish(self.owner, self.chair, action="product.withdraw")
        event = run(self.owner, "product.metadata", self.chair, revision_of(Product, self.chair),
                    seo_title="Chair SEO title", seo_description="Chair SEO description", reason="Synthetic reviewed defaults")
        self.assertEqual(event.after["seo_description"], "Chair SEO description")
        run(self.owner, "category.metadata", self.chairs, revision_of(Category, self.chairs),
            seo_title="Chair category title", seo_description="Chair category description", reason="Synthetic")
        publish(self.owner, self.chair)
        response = self.client.get(storefront("product", "chair"))
        self.assertContains(response, "<title>Chair SEO title | Synthetic discovery store</title>", html=True)
        self.assertContains(response, 'content="Chair SEO description"')
        self.assertContains(response, "Synthetic chair")
        self.assertContains(self.client.get(storefront("category", "chairs")), "Chair category description")
        publish(self.owner, self.chair, action="product.withdraw")
        run(self.owner, "product.metadata", self.chair, revision_of(Product, self.chair),
            seo_title="", seo_description="", reason="Restore defaults")
        publish(self.owner, self.chair)
        self.assertContains(self.client.get(storefront("product", "chair")), "<title>Synthetic chair | Synthetic discovery store</title>", html=True)

    def test_queries_point_to_base_canonical_not_separate_index_entries(self):
        for route, args, query in (
            ("product", ("chair",), {"sku": "CHAIR-REGULAR"}),
            ("category", ("chairs",), {"q": "chair", "child_page": "2"}),
            ("products", (), {"page": "2", "q": "chair"}),
            ("collection", ("everyday",), {"sort": "price-asc"}),
            ("home", (), {"ignored": "1"}),
        ):
            with self.subTest(route=route):
                path = storefront(route, *args)
                response = self.client.get(path, query)
                self.assert_canonical(response, path)
                self.assertEqual(response["X-Robots-Tag"], "noindex, follow")

    def test_sitemap_is_exact_public_canonical_inventory(self):
        expected = {storefront(route) for route in ("home", "categories", "collections", "products")}
        expected |= {storefront("category", slug) for slug in ("furniture", "chairs", "apparel")}
        expected |= {storefront("product", slug) for slug in ("chair", "shirt")}
        expected.add(storefront("collection", "everyday"))
        before = (CatalogueChange.objects.count(), StockLedger.objects.count(), PublicSlugAlias.objects.count())
        urls = self.sitemap_locations()
        self.assertEqual(set(urls), {"http://testserver" + path for path in expected})
        self.assertEqual(urls, self.sitemap_locations())
        for url in urls:
            self.assertNotIn("?", url)
            self.assertNotIn("/media/", url)
            self.assertNotIn("/merchant/", url)
            self.assertNotIn("cart-intent", url)
            self.assertNotIn("checkout", url)
        self.assertEqual(before, (CatalogueChange.objects.count(), StockLedger.objects.count(), PublicSlugAlias.objects.count()))
        self.assertEqual(self.client.head(reverse("storefront-sitemap")).status_code, 200)
        self.assertEqual(self.client.post(reverse("storefront-sitemap")).status_code, 405)

    def test_sitemap_overflow_fails_without_partial_inventory(self):
        with patch("catalogue.public_discoverability.MAX_SITEMAP_URLS", 5):
            response = self.client.get(reverse("storefront-sitemap"))
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, "private", status_code=503)
        self.assertNotContains(response, "<urlset", status_code=503)

    def test_private_and_error_pages_have_no_public_metadata(self):
        for path in (storefront("product", "private-draft"), storefront("product", "private-archive"),
                     storefront("category", "private-branch"), storefront("collection", "private-range"),
                     storefront("product", "missing")):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404)
            self.assertNotContains(response, 'rel="canonical"', status_code=404)
            self.assertNotContains(response, 'name="description"', status_code=404)
            self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")
        response = self.client.get(storefront("cart-intent"))
        self.assertNotContains(response, 'rel="canonical"')
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")

    def test_owner_rename_keeps_identity_audit_and_direct_canonical_target(self):
        before = (list(Variant.objects.filter(product_id=self.chair).order_by("pk").values_list("pk", "sku", "on_hand", "price_revision")),
                  list(ProductMedia.objects.filter(product_id=self.chair).values_list("pk", flat=True)),
                  StockLedger.objects.count())
        body = payload(revision_of(Product, self.chair), slug="updated-chair", confirm="on", reason="Reviewed synthetic change")
        event = execute_catalogue(self.owner.user, "product.slug", self.chair, body)
        replay = execute_catalogue(self.owner.user, "product.slug", self.chair, body)
        self.assertEqual(event.pk, replay.pk)
        self.assertEqual((event.target_id, event.before["slug"], event.after["slug"]), (self.chair, "chair", "updated-chair"))
        self.assertEqual(PublicSlugAlias.objects.get(namespace="product", slug="chair").product_id, self.chair)
        self.rename("product", self.chair, "current-chair")
        for old in ("chair", "updated-chair"):
            url = storefront("product", old)
            response = self.client.get(url, {"next": "https://example.invalid/", "sku": "CHAIR-SALE"})
            self.assertRedirects(response, storefront("product", "current-chair"), fetch_redirect_response=False)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(self.client.post(url).status_code, 405)
            self.assertNotIn("http://testserver" + url, self.sitemap_locations())
        self.assert_canonical(self.client.get(storefront("product", "current-chair")), storefront("product", "current-chair"))
        self.assertIn("http://testserver" + storefront("product", "current-chair"), self.sitemap_locations())
        self.assertEqual(before, (list(Variant.objects.filter(product_id=self.chair).order_by("pk").values_list("pk", "sku", "on_hand", "price_revision")),
                                  list(ProductMedia.objects.filter(product_id=self.chair).values_list("pk", flat=True)),
                                  StockLedger.objects.count()))

    def test_alias_rechecks_withdrawal_republication_and_archive(self):
        self.rename("product", self.chair, "updated-chair")
        old, current = storefront("product", "chair"), storefront("product", "updated-chair")
        self.assertRedirects(self.client.get(old), current, fetch_redirect_response=False)
        publish(self.owner, self.chair, action="product.withdraw")
        for path in (old, current, storefront("product-image", "updated-chair", "chair.png")):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404)
            self.assertNotIn("Location", response)
        self.assertNotIn("http://testserver" + current, self.sitemap_locations())
        publish(self.owner, self.chair)
        self.assertRedirects(self.client.get(old), current, fetch_redirect_response=False)
        self.assertIn("http://testserver" + current, self.sitemap_locations())
        publish(self.owner, self.chair, action="product.archive")
        self.assertEqual(self.client.get(old).status_code, 404)
        self.assertEqual(self.client.get(current).status_code, 404)

    def test_category_alias_follows_stable_record_after_reparent_and_hides_empty_branch(self):
        self.rename("category", self.chairs, "dining-chairs")
        old, current = storefront("category", "chairs"), storefront("category", "dining-chairs")
        self.assertRedirects(self.client.get(old), current, fetch_redirect_response=False)
        run(self.owner, "category.edit", self.chairs, revision_of(Category, self.chairs),
            name="Chairs", parent=self.seating)
        self.assert_canonical(self.client.get(current), current)
        self.assertContains(self.client.get(current), storefront("product", "chair"))
        self.assertContains(self.client.get(storefront("category", "seating")), current)
        self.assertContains(self.client.get(storefront("product", "chair")), current)
        self.assertRedirects(self.client.get(old), current, fetch_redirect_response=False)
        self.assertIn("http://testserver" + current, self.sitemap_locations())
        self.assertNotIn("http://testserver" + old, self.sitemap_locations())
        publish(self.owner, self.chair, action="product.withdraw")
        self.assertEqual(self.client.get(old).status_code, 404)
        self.assertEqual(self.client.get(current).status_code, 404)
        self.assertNotIn("http://testserver" + current, self.sitemap_locations())

    def test_slug_commands_reject_private_targets_collision_reuse_and_invalid_input(self):
        self.rename("product", self.chair, "updated-chair")
        self.rename("category", self.chairs, "dining-chairs")
        before = (CatalogueChange.objects.count(), PublicSlugAlias.objects.count())
        for namespace, target, slug in (
            ("product", self.chair, "updated-chair"), ("product", self.chair, "shirt"),
            ("product", self.chair, "private-draft"), ("product", self.chair, "chair"),
            ("product", self.shirt, "chair"), ("category", self.chairs, "chairs"),
            ("category", self.chairs, "apparel"), ("category", self.chairs, "private-branch"),
            ("product", self.draft, "not-public"), ("product", self.archived, "not-public"),
            ("category", self.private_category, "not-public"), ("product", self.chair, "https://example.invalid"),
        ):
            with self.subTest(namespace=namespace, slug=slug), self.assertRaises(CatalogueInvalid):
                self.rename(namespace, target, slug)
        with self.assertRaises(CatalogueInvalid):
            run(self.owner, "category.create", name="Alias collision", slug="chairs", parent="")
        with self.assertRaises(CatalogueInvalid):
            run(self.owner, "product.create", title="Alias collision", slug="chair", description="",
                category=self.chairs, collections=[], attributes="{}")
        with self.assertRaises(CatalogueInvalid):
            run(self.owner, "product.slug", self.chair, revision_of(Product, self.chair),
                slug="different", confirm="", reason="Not confirmed")
        with self.assertRaises(CatalogueConflict):
            run(self.owner, "product.slug", self.chair, revision_of(Product, self.chair) - 1,
                slug="different", confirm="on", reason="Stale")
        self.assertEqual(before, (CatalogueChange.objects.count(), PublicSlugAlias.objects.count()))

    def test_slug_change_and_metadata_permissions_and_direct_command_denial(self):
        before = (CatalogueChange.objects.count(), PublicSlugAlias.objects.count())
        for actor in (self.staff, self.limited_owner):
            for namespace, pk in (("product", self.chair), ("category", self.chairs)):
                with self.assertRaises(PermissionDenied):
                    self.rename(namespace, pk, "denied", member=actor)
                self.client.force_login(actor.user)
                url = reverse("merchant-catalogue-edit", args=(namespace + ".slug", pk))
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, payload(1, slug="denied", confirm="on", reason="Denied")).status_code, 403)
        with self.assertRaises(PermissionDenied):
            run(self.limited_owner, "product.metadata", self.draft, revision_of(Product, self.draft),
                seo_title="Denied", seo_description="Denied", reason="Denied")
        self.assertEqual(before, (CatalogueChange.objects.count(), PublicSlugAlias.objects.count()))

    def test_alias_database_target_shape_and_reservation_protect_former_url(self):
        self.rename("category", self.chairs, "dining-chairs")
        self.assertEqual(PublicSlugAlias.objects.get(namespace="category", slug="chairs").category_id, self.chairs)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PublicSlugAlias.objects.create(store=self.store, namespace="category", slug="invalid", product_id=self.chair)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PublicSlugAlias.objects.create(store=self.store, namespace="category", slug="chairs", category_id=self.apparel)
        # Once a public alias is recorded it remains reserved; even after a
        # category becomes unreferenced it cannot be deleted into reassignment.
        self.rename("category", self.apparel, "clothing")
        publish(self.owner, self.shirt, action="product.withdraw")
        run(self.owner, "product.edit", self.shirt, revision_of(Product, self.shirt),
            title="Synthetic shirt", description="Moved", category=self.private_category,
            collections=[self.collection], attributes="{}")
        with self.assertRaisesMessage(CatalogueConflict, "former public URLs"):
            run(self.owner, "category.delete", self.apparel, revision_of(Category, self.apparel), confirm="on")
        self.assertEqual(self.client.get(storefront("category", "apparel")).status_code, 404)

    def test_saved_intent_follows_identity_but_old_mutation_media_urls_do_not(self):
        self.assertEqual(self.client.post(storefront("add-cart-intent", "chair"), {"sku": "CHAIR-REGULAR"}).status_code, 302)
        self.rename("product", self.chair, "updated-chair")
        response = self.client.get(storefront("cart-intent"))
        self.assertContains(response, "CHAIR-REGULAR")
        self.assertContains(response, storefront("product", "updated-chair"))
        self.assertEqual(self.client.post(storefront("add-cart-intent", "chair"), {"sku": "CHAIR-REGULAR"}).status_code, 404)
        self.assertEqual(self.client.get(storefront("product-image", "chair", "chair.png")).status_code, 404)
        image = self.client.get(storefront("product-image", "updated-chair", "chair.png"))
        self.assertEqual(image.status_code, 200)
        self.assertTrue(b"".join(image.streaming_content).startswith(b"\x89PNG"))
        publish(self.owner, self.chair, action="product.withdraw")
        receipt = self.client.get(storefront("cart-intent"))
        self.assertNotContains(receipt, "CHAIR-REGULAR")
        self.assertContains(receipt, "no longer available")

    def test_integrated_reparent_canonical_sitemap_and_active_expired_selected_sku(self):
        path = storefront("product", "chair")
        category_path = storefront("category", "chairs")
        with patch("catalogue.public_pricing.pricing_instant", return_value=AT):
            sale = self.client.get(path, {"sku": "CHAIR-SALE"})
            regular = self.client.get(path, {"sku": "CHAIR-REGULAR"})
        self.assert_canonical(sale, path)
        self.assert_canonical(regular, path)
        self.assertTrue(sale.context["selected"].sale_is_active)
        self.assertFalse(regular.context["selected"].sale_is_active)
        self.assertContains(sale, "Sale price: ₹1800.00")
        self.assertContains(regular, "₹2100.00")
        before = StockLedger.objects.count()
        run(self.owner, "category.edit", self.chairs, revision_of(Category, self.chairs),
            name="Chairs", parent=self.seating)
        with patch("catalogue.public_pricing.pricing_instant", return_value=END + timedelta(seconds=1)):
            expired = self.client.get(path, {"sku": "CHAIR-SALE"})
        self.assert_canonical(expired, path)
        self.assertContains(expired, storefront("category", "seating"))
        self.assertContains(expired, category_path)
        self.assertFalse(expired.context["selected"].sale_is_active)
        self.assertContains(expired, "₹2400.00")
        self.assertNotContains(expired, "Sale price:")
        locations = self.sitemap_locations()
        for public in (path, category_path, storefront("category", "seating")):
            self.assertIn("http://testserver" + public, locations)
        self.assertNotIn("http://testserver" + storefront("product", "private-draft"), locations)
        self.assertEqual(StockLedger.objects.count(), before)
