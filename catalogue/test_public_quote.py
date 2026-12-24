"""P03_07 server pricing, quote ownership, stale requote and explicit confirmation."""
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from . import test_public_cart as cart_fixtures
from .cart_services import session_binding
from .delivery_services import save_delivery_rule
from .models import ShopCart, ShopCartLine, ShopQuote, ShopQuoteCommand, Variant
from .quote_services import POLICY_VERSION, QUOTE_LIFETIME, require_confirmed_quote
from .services import CatalogueConflict
from .test_public_browse import storefront
from .test_publication import publish, run
from .test_public_pricing import AT, END, schedule
from .test_stock import post


class PublicQuoteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cart_fixtures.PublicCartTests.setUpTestData.__func__(cls)

    rule = cart_fixtures.PublicCartTests.rule
    page = cart_fixtures.PublicCartTests.page
    add = cart_fixtures.PublicCartTests.add
    change = cart_fixtures.PublicCartTests.change
    two_items = cart_fixtures.PublicCartTests.two_items
    stock = cart_fixtures.PublicCartTests.stock

    def ready(self, *, fee="0.00", qty="1"):
        receipt = self.rule(fee=Decimal(fee))
        self.assertEqual(self.add(qty=qty).status_code, 302)
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        return receipt

    def fields(self, action="issue", client=None):
        page = self.page(client).context
        quote = page["quote"]
        return {
            "action": action,
            "revision": str(quote.cart_revision if action == "confirm" and quote else page["cart_revision"]),
            "quote_version": str(page["quote_version"]), "quote_ref": str(page["quote_ref"]),
            "operation_id": str(uuid.uuid4()),
        }

    def submit(self, action="issue", client=None, **extra):
        client = client or self.client
        data = self.fields(action, client)
        data.update(extra)
        return client.post(storefront("cart-quote"), data)

    def issue(self):
        self.assertEqual(self.submit().status_code, 302)
        return ShopQuote.objects.latest("pk")

    def confirmed(self):
        self.issue()
        self.assertEqual(self.submit("confirm").status_code, 302)
        return ShopQuote.objects.latest("pk")

    def bound(self, quote):
        return require_confirmed_quote(session_binding(self.client.session), quote_version=quote.version,
                                       quote_ref=quote.reference)

    def test_inclusive_fixture_exact_amount_and_explicit_confirmation(self):
        self.ready()
        before = self.stock()
        quote = self.issue()
        self.assertEqual(quote.currency, "INR")
        self.assertEqual(quote.policy_version, POLICY_VERSION)
        self.assertEqual((quote.regular_subtotal, quote.discount, quote.subtotal, quote.additional_tax,
                          quote.delivery_fee, quote.total),
                         (Decimal("2400.00"), Decimal("0.00"), Decimal("2400.00"),
                          Decimal("0.00"), Decimal("0.00"), Decimal("2400.00")))
        self.assertEqual(quote.lines[0]["sku"], "CART-CHAIR")
        self.assertIsNone(quote.confirmed_at)
        self.assertEqual(quote.expires_at - quote.issued_at, QUOTE_LIFETIME)
        self.assertContains(self.page(), "Synthetic quote total (INR)")
        self.assertContains(self.page(), "₹2400.00")
        with self.assertRaises(CatalogueConflict):
            self.bound(quote)
        self.assertEqual(self.submit("confirm").status_code, 302)
        quote.refresh_from_db()
        self.assertIsNotNone(quote.confirmed_at)
        self.assertEqual(self.bound(quote)[1].pk, quote.pk)
        self.assertContains(self.page(), "Quote confirmed. Stock is not reserved")
        self.assertEqual(self.stock(), before)

    def test_shipping_once_and_decimal_breakdown_across_lines(self):
        self.rule(fee=Decimal("100.00"))
        self.two_items()
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        quote = self.issue()
        self.assertEqual((quote.subtotal, quote.delivery_fee, quote.total),
                         (Decimal("4800.00"), Decimal("100.00"), Decimal("4900.00")))
        self.assertEqual(len(quote.lines), 2)
        self.assertEqual(quote.lines[0]["rule_id"], quote.lines[1]["rule_id"])
        self.assertContains(self.page(), "₹4900.00")

    def test_stale_regular_price_produces_unconfirmed_new_version(self):
        self.ready()
        old = self.issue()
        confirm = self.fields("confirm")
        publish(self.owner, self.chair, action="product.withdraw")
        variant = Variant.objects.get(pk=self.first)
        run(self.owner, "variant.price", self.first, variant.revision, regular_price="2500.00",
            sale_price="", reason="Synthetic price update")
        publish(self.owner, self.chair)
        response = self.client.post(storefront("cart-quote"), confirm)
        self.assertContains(response, "explicitly confirm the new quote", status_code=409)
        current = ShopQuote.objects.latest("pk")
        self.assertEqual((current.version, current.total), (2, Decimal("2500.00")))
        self.assertIsNone(current.confirmed_at)
        old.refresh_from_db()
        self.assertEqual(old.total, Decimal("2400.00"))
        self.assertIsNone(old.confirmed_at)
        self.assertEqual(self.client.post(storefront("cart-quote"), confirm).status_code, 409)
        self.assertEqual(ShopQuote.objects.count(), 2)
        self.assertEqual(self.submit("confirm").status_code, 302)
        self.assertEqual(self.bound(current)[1].pk, current.pk)

    def test_sale_boundary_reprices_without_extra_tax(self):
        publish(self.owner, self.chair, action="product.withdraw")
        variant = Variant.objects.get(pk=self.first)
        run(self.owner, "variant.price", self.first, variant.revision, regular_price="2400.00",
            sale_price="1800.00", reason="Synthetic sale")
        schedule(self.owner, self.first)
        publish(self.owner, self.chair)
        self.ready()
        # Issue one minute before sale end; quote TTL alone does not explain expiry.
        with patch("catalogue.cart_services.pricing_instant", return_value=END-timedelta(minutes=1)):
            active = self.issue()
            stale_form = self.fields("confirm")
            self.assertEqual((active.discount, active.total), (Decimal("600.00"), Decimal("1800.00")))
            self.assertContains(self.page(), "₹1800.00")
        with patch("catalogue.cart_services.pricing_instant", return_value=END):
            self.assertGreater(active.expires_at, END)
            response = self.client.post(storefront("cart-quote"), stale_form)
            self.assertEqual(response.status_code, 409)
            latest = ShopQuote.objects.latest("pk")
            self.assertEqual((latest.discount, latest.total), (Decimal("0.00"), Decimal("2400.00")))
            self.assertFalse(latest.lines[0]["sale_active"])
            self.assertIsNone(latest.confirmed_at)

    def test_expired_quote_reissues_at_exact_boundary(self):
        self.ready()
        with patch("catalogue.cart_services.pricing_instant", return_value=AT):
            old = self.issue()
            stale_form = self.fields("confirm")
        with patch("catalogue.cart_services.pricing_instant", return_value=AT + QUOTE_LIFETIME):
            self.assertTrue(self.page().context["quote_stale"])
            self.assertEqual(self.client.post(storefront("cart-quote"), stale_form).status_code, 409)
            self.assertEqual(ShopQuote.objects.latest("pk").version, 2)
            self.assertIsNone(ShopQuote.objects.latest("pk").confirmed_at)

    def test_client_money_fields_and_duplicate_reference_never_accepted(self):
        self.ready()
        for fields in ({"total": "0.01"}, {"currency": "USD"}, {"delivery_fee": "0"},
                       {"quote_version": ["0", "1"]}, {"quote_ref": str(uuid.uuid4())}, {"method": "pickup"}):
            self.assertEqual(self.submit(**fields).status_code, 400)
        self.assertEqual(ShopQuote.objects.count(), 0)
        quote = self.issue()
        self.assertEqual(self.submit("confirm", total="1.00").status_code, 400)
        quote.refresh_from_db()
        self.assertIsNone(quote.confirmed_at)

    def test_exact_issue_and_confirmation_replay_are_idempotent(self):
        self.ready()
        url = storefront("cart-quote")
        data = self.fields()
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(ShopQuote.objects.count(), 1)
        self.assertEqual(ShopQuoteCommand.objects.count(), 1)
        self.assertEqual(self.client.post(url, {**data, "revision": "0"}).status_code, 409)
        confirm = self.fields("confirm")
        self.assertEqual(self.client.post(url, confirm).status_code, 302)
        stamp = ShopQuote.objects.get().confirmed_at
        self.assertEqual(self.client.post(url, confirm).status_code, 302)
        self.assertEqual(ShopQuote.objects.get().confirmed_at, stamp)
        self.assertEqual(ShopQuoteCommand.objects.count(), 2)

    def test_wrong_session_cannot_confirm_another_quote(self):
        self.ready()
        self.issue()
        confirm = self.fields("confirm")
        stranger = Client()
        self.assertEqual(stranger.post(storefront("cart-quote"), confirm).status_code, 400)
        self.assertEqual(self.add(client=stranger).status_code, 302)
        self.assertEqual(self.change("delivery", client=stranger, pin="012345").status_code, 302)
        self.assertEqual(self.submit(client=stranger).status_code, 302)
        self.assertEqual(stranger.post(storefront("cart-quote"), confirm).status_code, 409)
        self.assertEqual(ShopQuote.objects.filter(confirmed_at__isnull=False).count(), 0)
        self.assertEqual(ShopQuoteCommand.objects.count(), 2)

    def test_mixed_rule_and_no_pin_cannot_issue(self):
        self.rule()
        self.rule(scope="variant", target_reference="CART-TABLE", decision="deny", fee=None, eta_days=None)
        self.two_items()
        self.assertEqual(self.submit().status_code, 409)
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        self.assertEqual(self.submit().status_code, 409)
        self.assertEqual(ShopQuote.objects.count(), 0)

    def test_stock_change_and_withdrawal_block_prior_confirmation(self):
        self.ready(qty="3")
        old = self.confirmed()
        form = self.fields("confirm")
        variant = Variant.objects.get(pk=self.first)
        post(self.owner, self.first, -1, revision=variant.stock_revision)
        self.assertEqual(self.client.post(storefront("cart-quote"), form).status_code, 409)
        self.assertIsNone(self.page().context["quote"])
        with self.assertRaises(CatalogueConflict):
            self.bound(old)
        publish(self.owner, self.chair, action="product.withdraw")
        page = self.page()
        self.assertNotContains(page, "CART-CHAIR")
        self.assertIsNone(page.context["quote"])
        self.assertEqual(ShopQuote.objects.count(), 1)

    def test_current_delivery_change_requotes_then_deny_blocks(self):
        rule = self.ready(fee="12.50")
        old = self.issue()
        confirm = self.fields("confirm")
        save_delivery_rule(self.owner.user, rule_id=rule.rule_id, operation_id=uuid.uuid4(),
                           expected_revision=1, decision="allow", fee=Decimal("100.00"), eta_days=3,
                           reason="Synthetic changed charge")
        self.assertEqual(self.client.post(storefront("cart-quote"), confirm).status_code, 409)
        newest = ShopQuote.objects.latest("pk")
        self.assertEqual((newest.total, newest.eta_days), (Decimal("2500.00"), 3))
        self.assertIsNone(newest.confirmed_at)
        newer_form = self.fields("confirm")
        save_delivery_rule(self.owner.user, rule_id=rule.rule_id, operation_id=uuid.uuid4(),
                           expected_revision=2, decision="deny", fee=None, eta_days=None,
                           reason="Synthetic deny")
        self.assertEqual(self.client.post(storefront("cart-quote"), newer_form).status_code, 409)
        self.assertEqual(ShopQuote.objects.count(), 2)
        self.assertIsNone(self.page().context["quote"])
        self.assertEqual(old.total, Decimal("2412.50"))

    def test_quantity_change_makes_confirmed_quote_stale(self):
        self.ready()
        old = self.confirmed()
        form = self.fields("confirm")
        line = ShopCartLine.objects.get()
        self.assertEqual(self.change("set", reference=str(line.reference), quantity="2").status_code, 302)
        self.assertTrue(self.page().context["quote_stale"])
        self.assertEqual(self.client.post(storefront("cart-quote"), form).status_code, 409)
        latest = ShopQuote.objects.latest("pk")
        self.assertEqual(latest.total, Decimal("4800.00"))
        self.assertIsNone(latest.confirmed_at)
        with self.assertRaises(CatalogueConflict):
            self.bound(old)

    def test_no_get_mutation_csrf_or_sitemap_leak(self):
        self.ready()
        self.assertEqual(ShopQuote.objects.count(), 0)
        self.assertEqual(self.client.get(storefront("cart-quote")).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(storefront("cart-quote"), {}).status_code, 403)
        self.issue()
        page = self.page()
        self.assertIn("no-store", page["Cache-Control"])
        self.assertEqual(page["X-Robots-Tag"], "noindex, nofollow")
        self.assertNotContains(self.client.get(reverse("storefront-sitemap")), storefront("cart-quote"))
        self.assertEqual(ShopQuote.objects.count(), 1)

    def test_database_money_and_version_constraints(self):
        self.ready()
        quote = self.issue()
        for update in ({"total": Decimal("0.01")}, {"additional_tax": Decimal("10.00")},
                       {"version": 0}, {"expires_at": quote.issued_at}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                ShopQuote.objects.filter(pk=quote.pk).update(**update)
        self.assertEqual(ShopQuote.objects.get().total, Decimal("2400.00"))
