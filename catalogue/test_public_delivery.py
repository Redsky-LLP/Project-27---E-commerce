"""P03_05: selected-SKU advisory PIN check through the owning evaluator."""
import uuid
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .delivery_services import evaluate_delivery, save_delivery_rule
from .models import CatalogueChange, Category, DeliveryRule, DeliveryRuleChange, Product, StockLedger, Variant
from .public_detail import CART_INTENT_KEY
from .test_public_browse import storefront
from .test_publication import create_draft, publish, revision_of, run
from .test_stock import post
from .tests import member_with_grants

PIN = "012345"
FEE = Decimal("12.50")


class PublicDeliveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic PIN store")
        cls.owner = member_with_grants(cls.store, "pin-owner", MerchantRole.OWNER, (
            MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT,
            MerchantPermission.CATEGORY_MANAGE, MerchantPermission.CATALOGUE_PRICE,
            MerchantPermission.CATALOGUE_PUBLISH, MerchantPermission.STOCK_VIEW,
            MerchantPermission.STOCK_ADJUST,
        ))
        cls.chair, cls.first, _ = create_draft(cls.owner, slug="pin-chair", sku="PIN-CHAIR-A")
        cls.second = run(cls.owner, "variant.create", product=cls.chair, sku="PIN-CHAIR-B",
                         label="Variant B", attributes="{}").target_id
        cls.sold = run(cls.owner, "variant.create", product=cls.chair, sku="PIN-CHAIR-C",
                       label="Variant C", attributes="{}").target_id
        for variant in (cls.second, cls.sold):
            run(cls.owner, "variant.price", variant, 1, regular_price="2400.00",
                sale_price="", reason="Synthetic price")
        publish(cls.owner, cls.chair)
        for variant in (cls.first, cls.second):
            post(cls.owner, variant, 2)
        cls.other, cls.other_variant, _ = create_draft(
            cls.owner, title="Other public product", slug="pin-other", sku="PIN-OTHER",
        )
        publish(cls.owner, cls.other)
        post(cls.owner, cls.other_variant, 2)
        cls.draft, _draft_variant, _ = create_draft(
            cls.owner, title="Private draft title", slug="pin-draft", sku="PIN-DRAFT-PRIVATE",
        )
        cls.archived, _archived_variant, _ = create_draft(
            cls.owner, title="Private archived title", slug="pin-archive", sku="PIN-ARCHIVE-PRIVATE",
        )
        publish(cls.owner, cls.archived)
        publish(cls.owner, cls.archived, action="product.archive")

    def rule(self, **overrides):
        args = dict(operation_id=uuid.uuid4(), expected_revision=0, scope="store", pin=PIN,
                    decision="allow", fee=FEE, eta_days=2, reason="Synthetic test rule")
        args.update(overrides)
        return save_delivery_rule(self.owner.user, **args)

    def detail(self, sku=None, *, client=None, slug="pin-chair"):
        return (client or self.client).get(storefront("product", slug), {} if sku is None else {"sku": sku})

    def check(self, sku="PIN-CHAIR-A", pin=PIN, *, slug="pin-chair", client=None, **extra):
        fields = {"sku": sku, "pin": pin, **extra}
        return (client or self.client).post(storefront("check-delivery", slug), fields)

    def state(self):
        return (
            CatalogueChange.objects.count(), StockLedger.objects.count(),
            list(Variant.objects.order_by("pk").values_list(
                "sku", "sellable", "regular_price", "price_revision", "on_hand", "stock_revision", "revision"
            )),
            list(DeliveryRule.objects.order_by("pk").values_list("pk", "decision", "fee", "eta_days", "revision")),
            DeliveryRuleChange.objects.count(),
        )

    def test_form_only_for_selected_in_stock_sku(self):
        url = storefront("check-delivery", "pin-chair")
        self.assertNotContains(self.detail(), url)
        current = self.detail("PIN-CHAIR-A")
        self.assertContains(current, url)
        self.assertContains(current, 'id="delivery-pin"')
        self.assertContains(current, 'name="sku" value="PIN-CHAIR-A"')
        self.assertNotContains(current, "Delivery available for this PIN.")
        self.assertNotContains(self.detail("PIN-CHAIR-C"), url)
        self.assertContains(self.detail("PIN-CHAIR-C"), "Out of stock")
        self.assertContains(current, "Add to cart")
        self.assertNotContains(self.detail("PIN-CHAIR-C"), "Add to cart")

    def test_allowed_matches_shared_evaluator_and_no_state_mutation(self):
        self.rule()
        expected = evaluate_delivery(self.first, PIN)
        before = self.state()
        response = self.check()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected"].pk, self.first)
        feedback = response.context["delivery_feedback"]
        self.assertEqual((feedback["eligible"], feedback["fee"], feedback["eta_days"]),
                         (expected.eligible, expected.fee, expected.eta_days))
        self.assertEqual(set(feedback), {"eligible", "fee", "eta_days", "message", "invalid_pin"})
        self.assertContains(response, "Delivery available for this PIN.")
        self.assertContains(response, "₹12.50")
        self.assertContains(response, "2 days")
        self.assertContains(response, "no payable quote is issued")
        self.assertEqual(self.state(), before)
        self.assertNotIn(CART_INTENT_KEY, self.client.session)

    def test_variant_override_and_switch_clears_previous_result(self):
        self.rule()
        self.rule(scope="variant", target_reference="PIN-CHAIR-B", decision="deny", fee=None, eta_days=None)
        self.assertContains(self.check(), "Delivery available for this PIN.")
        declined = self.check("PIN-CHAIR-B")
        self.assertContains(declined, "Delivery is not available for this PIN.")
        self.assertFalse(declined.context["delivery_feedback"]["eligible"])
        self.assertEqual(evaluate_delivery(self.second, PIN).code, "explicit_deny")
        self.assertNotContains(declined, "₹12.50")
        self.assertNotContains(self.detail("PIN-CHAIR-A"), "Delivery available for this PIN.")

    def test_absent_policy_and_invalid_pin_fail_closed(self):
        self.assertContains(self.check(), "Delivery is not available for this PIN.")
        self.rule()
        for raw in ("", "01234", "0123457", "01234*", "１２３４５６", "<script>alert(1)</script>"):
            with self.subTest(raw=raw):
                response = self.check(pin=raw)
                self.assertContains(response, "Enter exactly six PIN digits.", status_code=400)
                self.assertFalse(response.context["delivery_feedback"]["eligible"])
                self.assertNotContains(response, "₹12.50", status_code=400)
                if raw:
                    self.assertNotContains(response, raw, status_code=400)
        self.assertContains(self.check(pin="012346"), "Delivery is not available for this PIN.")
        normalized = self.check(pin=" 012345 ")
        self.assertEqual(normalized.context["delivery_pin"], PIN)
        self.assertContains(normalized, "Delivery available for this PIN.")

    def test_ambiguous_category_result_is_generic_without_policy_terms(self):
        category = Product.objects.get(pk=self.chair).category_id
        parent = run(self.owner, "category.create", name="Synthetic parent", slug="pin-parent", parent="").target_id
        run(self.owner, "category.edit", category, revision_of(Category, category),
            name="Synthetic child", parent=parent)
        self.rule(scope="category", target_reference="pin-chair-category")
        self.rule(scope="category", target_reference="pin-parent")
        result = evaluate_delivery(self.first, PIN)
        self.assertEqual(result.code, "ambiguous_category")
        response = self.check()
        self.assertContains(response, "Delivery could not be confirmed for this PIN.")
        self.assertFalse(response.context["delivery_feedback"]["eligible"])
        self.assertNotContains(response, "₹12.50")
        self.assertNotContains(response, "ambiguous_category")

    def test_csrf_post_only_noncacheable_and_no_sitemap_entry(self):
        self.rule()
        client = Client(enforce_csrf_checks=True)
        url = storefront("check-delivery", "pin-chair")
        self.assertEqual(client.get(url).status_code, 405)
        self.assertEqual(client.head(url).status_code, 405)
        self.detail("PIN-CHAIR-A", client=client)
        self.assertEqual(self.check(client=client).status_code, 403)
        response = self.check(client=client, csrfmiddlewaretoken=client.cookies["csrftoken"].value)
        self.assertContains(response, "Delivery available for this PIN.")
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotContains(response, 'rel="canonical"')
        self.assertNotContains(response, "?pin=")
        self.assertNotContains(client.get(reverse("storefront-sitemap")), url)

    def test_foreign_private_or_missing_sku_not_echoed(self):
        self.rule()
        for sku in ("PIN-OTHER", "PIN-DRAFT-PRIVATE", "PIN-ARCHIVE-PRIVATE", "", "pin-chair-a"):
            with self.subTest(sku=sku):
                response = self.check(sku)
                self.assertEqual(response.status_code, 400)
                self.assertIsNone(response.context["selected"])
                self.assertNotIn("delivery_feedback", response.context)
                if sku:
                    self.assertNotContains(response, sku, status_code=400)
        for slug, title in (("pin-draft", "Private draft title"), ("pin-archive", "Private archived title"),
                            ("missing-product", "Delivery available for this PIN.")):
            response = self.check(slug=slug)
            self.assertNotContains(response, title, status_code=404)

    def test_sold_out_variant_direct_check_denied(self):
        self.rule()
        response = self.check("PIN-CHAIR-C")
        self.assertContains(response, "this variant is out of stock", status_code=409)
        self.assertNotContains(response, "Delivery available for this PIN.", status_code=409)
        self.assertNotContains(response, "₹12.50", status_code=409)

    def test_rule_change_and_withdrawal_read_current_state(self):
        change = self.rule()
        self.assertContains(self.check(), "Delivery available for this PIN.")
        save_delivery_rule(self.owner.user, rule_id=change.rule_id,
                           operation_id=uuid.uuid4(), expected_revision=1,
                           decision="deny", fee=None, eta_days=None, reason="Synthetic deny")
        self.assertContains(self.check(), "Delivery is not available for this PIN.")
        publish(self.owner, self.chair, action="product.withdraw")
        self.assertEqual(self.check().status_code, 404)

    def test_old_slug_post_denied_and_current_slug_evaluated(self):
        self.rule()
        run(self.owner, "product.slug", self.chair, revision_of(Product, self.chair),
            slug="pin-chair-new", confirm="on", reason="Synthetic public URL change")
        old = self.detail("PIN-CHAIR-A")
        self.assertEqual(old.status_code, 302)
        self.assertEqual(self.check().status_code, 404)
        self.assertContains(self.check(slug="pin-chair-new"), "Delivery available for this PIN.")

    def test_extra_fields_duplicate_inputs_and_session_isolation(self):
        self.rule()
        self.client.post(storefront("add-cart-intent", "pin-chair"), {"sku": "PIN-CHAIR-B"})
        before = dict(self.client.session)
        self.assertIn(CART_INTENT_KEY, before)
        foreign_session = Client()
        self.assertContains(self.check(client=foreign_session), "Delivery available for this PIN.")
        self.assertNotIn(CART_INTENT_KEY, foreign_session.session)
        self.assertContains(self.check(), "Delivery available for this PIN.")
        url = storefront("check-delivery", "pin-chair")
        for data in (
            {"sku": "PIN-CHAIR-A", "pin": PIN, "fee": "0.00"},
            {"sku": "PIN-CHAIR-A", "pin": PIN, "method": "pickup"},
            {"sku": "PIN-CHAIR-A", "pin": [PIN, "012346"]},
            {"sku": ["PIN-CHAIR-A", "PIN-CHAIR-B"], "pin": PIN},
        ):
            response = self.client.post(url, data)
            self.assertContains(response, "Submit only one selected SKU and one PIN code.", status_code=400)
        self.assertEqual(self.client.post(url + "?pin=012346", {"sku": "PIN-CHAIR-A", "pin": PIN}).status_code, 400)
        self.assertEqual(dict(self.client.session), before)
