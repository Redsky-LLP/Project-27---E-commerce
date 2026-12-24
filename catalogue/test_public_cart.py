"""P03_06 authoritative cart and shared delivery policy regression."""
import uuid
from decimal import Decimal
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import MerchantRole, MerchantStore
from .delivery_services import evaluate_delivery, save_delivery_rule
from .models import ShopCart, ShopCartChange, ShopCartLine, StockLedger, Variant
from .test_public_browse import storefront
from .test_publication import create_draft, publish, run
from .test_public_pricing import AT, END, schedule
from .test_stock import OWNER_PERMISSIONS, post
from .tests import member_with_grants


class PublicCartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic cart store")
        cls.owner = member_with_grants(cls.store, "cart-owner", MerchantRole.OWNER, OWNER_PERMISSIONS)
        cls.chair, cls.first, _ = create_draft(cls.owner, slug="cart-chair", sku="CART-CHAIR")
        cls.other, cls.second, _ = create_draft(cls.owner, title="Synthetic table", slug="cart-table", sku="CART-TABLE")
        for product, variant in ((cls.chair, cls.first), (cls.other, cls.second)):
            publish(cls.owner, product)
            post(cls.owner, variant, 3)
        cls.draft, cls.private, _ = create_draft(cls.owner, title="Private cart product", slug="cart-private", sku="CART-PRIVATE")
        post(cls.owner, cls.private, 2)

    def rule(self, **overrides):
        args = dict(operation_id=uuid.uuid4(), expected_revision=0, scope="store", pin="012345",
                    decision="allow", fee=Decimal("12.50"), eta_days=2, reason="Synthetic cart rule")
        args.update(overrides)
        return save_delivery_rule(self.owner.user, **args)

    def page(self, client=None):
        return (client or self.client).get(storefront("cart"))

    def add(self, sku="CART-CHAIR", slug="cart-chair", qty="1", client=None, **kwargs):
        client = client or self.client
        revision = self.page(client).context["cart_revision"]
        return client.post(storefront("cart-add", slug), {
            "sku": sku, "quantity": qty, "operation_id": str(uuid.uuid4()), "revision": str(revision), **kwargs,
        })

    def change(self, action, client=None, **fields):
        client = client or self.client
        return client.post(storefront("cart-change"), {
            "action": action, "operation_id": str(uuid.uuid4()),
            "revision": str(self.page(client).context["cart_revision"]), **fields,
        })

    def two_items(self):
        self.assertEqual(self.add().status_code, 302)
        self.assertEqual(self.add("CART-TABLE", "cart-table").status_code, 302)

    def stock(self):
        return (list(Variant.objects.order_by("pk").values_list("pk", "on_hand", "stock_revision")),
                StockLedger.objects.count())

    def test_product_form_and_empty_cart_are_read_only(self):
        page = self.client.get(storefront("product", "cart-chair"), {"sku": "CART-CHAIR"})
        self.assertContains(page, storefront("cart-add", "cart-chair"))
        self.assertContains(page, 'name="quantity"')
        self.assertContains(self.page(), "Your cart is empty.")
        self.assertEqual(ShopCart.objects.count(), 0)
        self.assertEqual(ShopCartChange.objects.count(), 0)

    def test_add_multiple_increment_update_remove_without_stock_write(self):
        before = self.stock()
        self.two_items()
        self.assertEqual(self.add().status_code, 302)
        chair = ShopCartLine.objects.get(variant_id=self.first)
        self.assertEqual(chair.quantity, 2)
        self.assertEqual(self.change("set", reference=str(chair.reference), quantity="3").status_code, 302)
        self.assertEqual(ShopCartLine.objects.get(pk=chair.pk).quantity, 3)
        self.assertContains(self.page(), "9600.00")
        self.assertEqual(self.change("remove", reference=str(chair.reference)).status_code, 302)
        self.assertEqual(ShopCartLine.objects.count(), 1)
        self.assertEqual(ShopCart.objects.get().revision, 5)
        self.assertEqual(ShopCartChange.objects.count(), 5)
        self.assertEqual(self.stock(), before)

    def test_exact_replay_stale_and_conflicting_operation(self):
        op = str(uuid.uuid4())
        self.assertEqual(self.add(operation_id=op, revision="0").status_code, 302)
        self.assertEqual(self.add(operation_id=op, revision="0").status_code, 302)
        self.assertEqual(self.add(qty="2", operation_id=op, revision="0").status_code, 409)
        self.assertEqual(self.add(revision="0").status_code, 409)
        self.assertEqual(ShopCart.objects.get().revision, 1)
        self.assertEqual(ShopCartLine.objects.get().quantity, 1)
        self.assertEqual(ShopCartChange.objects.count(), 1)

    def test_bad_quantity_foreign_private_and_amount_tampering(self):
        for qty in ("0", "-1", "100", "1.5", "２", "9999999999999999"):
            self.assertEqual(self.add(qty=qty).status_code, 400)
        self.assertEqual(self.add(qty="4").status_code, 409)
        self.assertEqual(self.add("CART-TABLE").status_code, 400)
        self.assertEqual(self.add("CART-PRIVATE", "cart-private").status_code, 400)
        self.assertEqual(self.add(amount="0.01").status_code, 400)
        self.assertEqual(self.add(store_id="2").status_code, 400)
        self.assertEqual(ShopCart.objects.count(), 0)
        self.assertEqual(ShopCartLine.objects.count(), 0)

    def test_session_isolation_foreign_line_and_session_rotation(self):
        self.assertEqual(self.add().status_code, 302)
        line = ShopCartLine.objects.get()
        stranger = Client()
        self.assertContains(self.page(stranger), "Your cart is empty.")
        self.assertEqual(self.add("CART-TABLE", "cart-table", client=stranger).status_code, 302)
        self.assertEqual(self.change("remove", client=stranger, reference=str(line.reference)).status_code, 400)
        self.assertEqual(self.change("set", client=stranger, reference=str(line.reference), quantity="2").status_code, 400)
        self.assertEqual(ShopCartLine.objects.get(pk=line.pk).quantity, 1)
        session = self.client.session
        session.flush()
        self.assertContains(self.page(), "Your cart is empty.")

    def test_csrf_method_and_no_index(self):
        client = Client(enforce_csrf_checks=True)
        path = storefront("cart-add", "cart-chair")
        self.assertEqual(client.get(path).status_code, 405)
        self.assertEqual(client.post(path, {}).status_code, 403)
        self.assertEqual(client.get(storefront("cart-change")).status_code, 405)
        product = client.get(storefront("product", "cart-chair"), {"sku": "CART-CHAIR"})
        result = client.post(path, {"sku": "CART-CHAIR", "quantity": "1",
                                    "revision": product.context["cart_revision"],
                                    "operation_id": str(product.context["cart_operation"]),
                                    "csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertEqual(result.status_code, 302)
        page = self.page(client)
        self.assertIn("no-store", page["Cache-Control"])
        self.assertEqual(page["X-Robots-Tag"], "noindex, nofollow")
        self.assertNotContains(page, 'rel="canonical"')
        self.assertNotContains(client.get(reverse("storefront-sitemap")), storefront("cart"))

    def test_same_rule_all_lines_and_product_parity(self):
        self.rule()
        self.two_items()
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        page = self.page()
        self.assertTrue(page.context["delivery_ok"])
        self.assertEqual(page.context["delivery_fee"], Decimal("12.50"))
        self.assertEqual(page.context["eta_days"], 2)
        for item in page.context["items"]:
            sku = item["variant"]
            self.assertEqual(item["delivery"], evaluate_delivery(sku.pk, "012345"))
        self.assertContains(page, "Illustrative delivery charge")
        self.assertContains(page, "not a payable quote")
        self.assertNotContains(page, 'name="pickup"')

    def test_mixed_denied_override_and_no_match_are_blocked(self):
        self.rule()
        self.rule(scope="variant", target_reference="CART-TABLE", decision="deny", fee=None, eta_days=None)
        self.two_items()
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        page = self.page()
        self.assertFalse(page.context["delivery_ok"])
        self.assertIsNone(page.context["delivery_fee"])
        self.assertEqual([i["delivery"].eligible for i in page.context["items"]], [True, False])
        self.assertContains(page, "Review the affected lines")
        self.assertEqual(self.change("delivery", pin="654321").status_code, 302)
        self.assertFalse(self.page().context["delivery_ok"])
        self.assertTrue(all(not i["delivery"].eligible for i in self.page().context["items"]))

    def test_different_rules_block_combination_even_if_same_terms(self):
        self.rule()
        self.rule(scope="product", target_reference="cart-table")
        self.two_items()
        self.change("delivery", pin="012345")
        page = self.page()
        self.assertTrue(all(item["delivery"].eligible for item in page.context["items"]))
        self.assertFalse(page.context["delivery_ok"])
        self.assertIsNone(page.context["delivery_fee"])
        self.assertContains(page, "Delivery charge combination is not confirmed.")

    def test_malformed_pin_pickup_and_duplicates_do_not_change_state(self):
        self.add()
        for pin in ("", "12345", "１２３４５６", "1234*5"):
            self.assertEqual(self.change("delivery", pin=pin).status_code, 400)
        self.assertEqual(self.change("delivery", pin="012345", method="pickup").status_code, 400)
        self.assertEqual(self.change("delivery", pin=["012345", "123456"]).status_code, 400)
        self.assertEqual(ShopCart.objects.get().pin, "")
        self.assertEqual(ShopCart.objects.get().revision, 1)

    def test_price_stock_and_publication_rechecked_on_read(self):
        self.add(qty="3")
        publish(self.owner, self.chair, action="product.withdraw")
        variant = Variant.objects.get(pk=self.first)
        run(self.owner, "variant.price", self.first, variant.revision, regular_price="2000.00",
            sale_price="", reason="Synthetic price update")
        publish(self.owner, self.chair)
        post(self.owner, self.first, -2, revision=variant.stock_revision)
        page = self.page()
        self.assertContains(page, "6000.00")
        self.assertFalse(page.context["stock_ok"])
        self.assertEqual(self.add().status_code, 409)
        line = ShopCartLine.objects.get()
        self.assertEqual(self.change("set", reference=str(line.reference), quantity="1").status_code, 302)
        publish(self.owner, self.chair, action="product.withdraw")
        page = self.page()
        self.assertContains(page, "Unavailable item")
        self.assertNotContains(page, "CART-CHAIR")
        self.assertIsNone(page.context["subtotal"])
        self.assertEqual(self.change("remove", reference=str(line.reference)).status_code, 302)

    def test_rule_revision_is_rechecked_without_cart_write(self):
        receipt = self.rule()
        self.add()
        self.change("delivery", pin="012345")
        self.assertTrue(self.page().context["delivery_ok"])
        save_delivery_rule(self.owner.user, rule_id=receipt.rule_id, operation_id=uuid.uuid4(),
                           expected_revision=1, decision="deny", fee=None, eta_days=None,
                           reason="Synthetic revoke")
        self.assertFalse(self.page().context["delivery_ok"])
        self.assertEqual(ShopCart.objects.get().revision, 2)

    def test_database_quantity_and_unique_variant_constraints(self):
        self.add()
        line = ShopCartLine.objects.get()
        for quantity in (0, 100):
            with self.assertRaises(IntegrityError), transaction.atomic():
                ShopCartLine.objects.filter(pk=line.pk).update(quantity=quantity)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ShopCartLine.objects.create(cart=line.cart, variant=line.variant, quantity=1)

    def test_current_sale_and_expiry_use_same_server_price_expression(self):
        publish(self.owner, self.chair, action="product.withdraw")
        variant = Variant.objects.get(pk=self.first)
        run(self.owner, "variant.price", self.first, variant.revision, regular_price="2400.00",
            sale_price="1800.00", reason="Synthetic sale")
        schedule(self.owner, self.first)
        publish(self.owner, self.chair)
        self.assertEqual(self.add(qty="2").status_code, 302)
        with patch("catalogue.cart_services.pricing_instant", return_value=AT):
            active = self.page()
            self.assertEqual(active.context["subtotal"], Decimal("3600.00"))
            self.assertContains(active, "Sale price")
        with patch("catalogue.cart_services.pricing_instant", return_value=END):
            expired = self.page()
            self.assertEqual(expired.context["subtotal"], Decimal("4800.00"))
            self.assertNotContains(expired, "Sale price:")
        self.assertEqual(ShopCart.objects.get().revision, 1)
