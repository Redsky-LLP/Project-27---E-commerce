"""P02 first checkpoint: actual P01 publication transitions and HTTP reads."""
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import MerchantRole, MerchantStore

from .models import CatalogueChange, Product, ProductMedia, StockLedger, Variant
from .public_reads import public_media, public_products, public_variants
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, create_draft, publish, revision_of, run
from .tests import member_with_grants


class PublicCatalogueBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic P02 store")
        cls.owner = member_with_grants(
            cls.store, "synthetic-owner", MerchantRole.OWNER, (VIEW, EDIT, CATEGORY, PRICE, PUBLISH),
        )
        cls.no_view = member_with_grants(cls.store, "synthetic-staff", permissions=())
        cls.live, cls.live_variant, cls.live_media = create_draft(cls.owner)
        # Include a retired image on the published product to prove media
        # visibility is narrower than product visibility.
        cls.retired = run(
            cls.owner, "media.create", product=cls.live, storage_key="shirt.png", alt_text="Retire this fixture",
        ).target_id
        run(cls.owner, "media.edit", cls.retired, revision_of(ProductMedia, cls.retired),
            storage_key="shirt.png", alt_text="Retired test fixture", status="retired")
        publish(cls.owner, cls.live)
        cls.draft, cls.draft_variant, cls.draft_media = create_draft(
            cls.owner, title="Private draft shirt", slug="draft-shirt", sku="DRAFT-01", key="shirt.png",
        )
        cls.archived, cls.archived_variant, cls.archived_media = create_draft(
            cls.owner, title="Archived chair", slug="archived-chair", sku="ARCHIVED-01", key="chair.png",
        )
        publish(cls.owner, cls.archived)
        publish(cls.owner, cls.archived, action="product.archive")

    def public_url(self, slug="synthetic-chair", key="chair.png"):
        return reverse("storefront:product-image", args=[slug, key])

    def test_published_product_variants_and_ready_images_only(self):
        self.assertEqual(list(public_products().values_list("pk", flat=True)), [self.live])
        self.assertEqual(list(public_variants().values_list("pk", flat=True)), [self.live_variant])
        self.assertEqual(list(public_media().values_list("pk", flat=True)), [self.live_media])
        self.assertFalse(public_products().filter(slug="draft-shirt").exists())
        self.assertFalse(public_products().filter(slug="archived-chair").exists())
        self.assertFalse(public_products().filter(slug="missing").exists())

    def test_sold_out_variant_remains_visible_without_stock_mutation(self):
        variant = public_variants().get(pk=self.live_variant)
        self.assertEqual(variant.on_hand, 0)
        self.assertTrue(variant.sellable)
        self.assertEqual(variant.stock_revision, 0)
        self.assertFalse(public_variants().filter(pk=self.live_variant, on_hand__gt=0).exists())
        self.assertEqual(StockLedger.objects.count(), 0)

    def test_public_image_get_head_and_no_mutation(self):
        before = (CatalogueChange.objects.count(), StockLedger.objects.count(),
                  Product.objects.get(pk=self.live).revision, Variant.objects.get(pk=self.live_variant).on_hand)
        response = self.client.get(self.public_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertIn("no-store", response["Cache-Control"])
        # Exhaust the test client stream so Django closes it safely.
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
        head = self.client.head(self.public_url())
        self.assertEqual(head.status_code, 200)
        self.assertIn("no-store", head["Cache-Control"])
        self.assertEqual(b"".join(head.streaming_content), b"")
        self.assertEqual((CatalogueChange.objects.count(), StockLedger.objects.count(),
                          Product.objects.get(pk=self.live).revision, Variant.objects.get(pk=self.live_variant).on_hand), before)

    def test_public_draft_archived_retired_unlinked_and_unknown_media_denied(self):
        for slug, key in (
            ("draft-shirt", "shirt.png"), ("archived-chair", "chair.png"),
            ("synthetic-chair", "shirt.png"), # retired
            ("draft-shirt", "chair.png"), # key exists elsewhere but isn't linked
            ("synthetic-chair", "unknown.png"), ("missing", "chair.png"),
        ):
            with self.subTest(slug=slug, key=key):
                response = self.client.get(self.public_url(slug, key))
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.content, b"Not found.")
                self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.get("/shop/media/synthetic-chair/..%2Fsettings.py/").status_code, 404)
        self.assertEqual(self.client.post(self.public_url()).status_code, 405)
        self.assertIn(Client(enforce_csrf_checks=True).post(self.public_url()).status_code, (403, 405))

    def test_withdrawal_rechecks_existing_public_url_and_republish_restores(self):
        response = self.client.get(self.public_url())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
        publish(self.owner, self.live, action="product.withdraw")
        self.assertFalse(public_products().filter(pk=self.live).exists())
        self.assertFalse(public_variants().filter(pk=self.live_variant).exists())
        self.assertEqual(self.client.get(self.public_url()).status_code, 404)
        publish(self.owner, self.live)
        response = self.client.get(self.public_url())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
        publish(self.owner, self.live, action="product.archive")
        self.assertEqual(self.client.get(self.public_url()).status_code, 404)

    def test_missing_image_file_is_denied_without_internal_path(self):
        with patch("catalogue.public_views.synthetic_image_path", return_value=None):
            response = self.client.get(self.public_url())
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.content, b"Not found.")

    def test_merchant_image_boundary_is_unchanged(self):
        merchant_image = reverse("merchant-catalogue-image", args=[self.draft_media])
        self.assertEqual(self.client.get(merchant_image).status_code, 302)
        self.client.force_login(self.no_view.user)
        self.assertEqual(self.client.get(merchant_image).status_code, 403)
        self.client.force_login(self.owner.user)
        self.assertEqual(self.client.get(self.public_url("draft-shirt", "shirt.png")).status_code, 404)
        response = self.client.get(merchant_image)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
