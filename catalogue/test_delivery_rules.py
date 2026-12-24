"""P03 first checkpoint: exact PIN policy, owner commands, failure paths."""
import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .delivery_services import evaluate_delivery, save_delivery_rule
from .models import Category, DeliveryRule, DeliveryRuleChange, Product, StockLedger
from .services import CatalogueConflict, CatalogueInvalid
from .test_publication import create_draft, publish, revision_of, run
from .tests import member_with_grants

PIN = "012345"  # Synthetic exact code, not actual merchant coverage.
FEE = Decimal("12.50")  # Explicit test-only arithmetic fixture, not live policy.


class DeliveryRuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic delivery store")
        cls.owner = member_with_grants(cls.store, "delivery-owner", MerchantRole.OWNER, (
            MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT,
            MerchantPermission.CATEGORY_MANAGE, MerchantPermission.CATALOGUE_PRICE,
            MerchantPermission.CATALOGUE_PUBLISH,
        ))
        cls.staff = member_with_grants(cls.store, "delivery-staff", permissions=MerchantPermission.values)
        cls.other_user = get_user_model().objects.create_user(username="delivery-unassociated")
        cls.product, cls.variant, _ = create_draft(cls.owner)
        cls.category = Product.objects.get(pk=cls.product).category_id
        cls.parent = run(cls.owner, "category.create", name="Parent", slug="parent", parent="").target_id
        run(cls.owner, "category.edit", cls.category, revision_of(Category, cls.category),
            name="Child", parent=cls.parent)
        publish(cls.owner, cls.product)
        cls.draft, cls.draft_variant, _ = create_draft(
            cls.owner, title="Other draft", slug="other-draft", sku="DRAFT-01",
        )

    def save(self, **overrides):
        args = dict(operation_id=uuid.uuid4(), expected_revision=0, scope="store",
                    pin=PIN, decision="allow", fee=FEE, eta_days=2, reason="Synthetic fixture")
        args.update(overrides)
        user = args.pop("user", self.owner.user)
        return save_delivery_rule(user, **args)

    def edit(self, rule_id, revision, **overrides):
        args = dict(rule_id=rule_id, operation_id=uuid.uuid4(), expected_revision=revision,
                    decision="deny", fee=None, eta_days=None, reason="Synthetic explicit deny")
        args.update(overrides)
        return save_delivery_rule(self.owner.user, **args)

    def test_exact_pin_with_no_match_or_invalid_input(self):
        self.assertEqual(evaluate_delivery(self.variant, PIN).code, "no_rule")
        self.save()
        self.assertTrue(evaluate_delivery(self.variant, " " + PIN + " ").eligible)
        self.assertEqual(evaluate_delivery(self.variant, "012346").code, "no_rule")
        for invalid in (None, 12345, "12345", "1234567", "01234*", "１２３４５６", "012 345", ""):
            with self.subTest(invalid=invalid):
                self.assertEqual(evaluate_delivery(self.variant, invalid).code, "invalid_pin")
        self.assertEqual(DeliveryRuleChange.objects.count(), 1)
        self.assertFalse(StockLedger.objects.exists())

    def test_store_category_product_variant_precedence_and_explicit_deny(self):
        store = self.save()
        self.assertEqual(evaluate_delivery(self.variant, PIN).rule_id, store.rule_id)
        category = self.save(scope="category", target_reference="synthetic-chair-category",
                             decision="deny", fee=None, eta_days=None)
        result = evaluate_delivery(self.variant, PIN)
        self.assertFalse(result.eligible)
        self.assertEqual((result.code, result.rule_id), ("explicit_deny", category.rule_id))
        product = self.save(scope="product", target_reference="synthetic-chair", fee=Decimal("0.00"))
        result = evaluate_delivery(self.variant, PIN)
        self.assertTrue(result.eligible)
        self.assertEqual((result.rule_id, result.fee), (product.rule_id, Decimal("0.00")))
        variant = self.save(scope="variant", target_reference="CHAIR-01",
                            decision="deny", fee=None, eta_days=None)
        result = evaluate_delivery(self.variant, PIN)
        self.assertEqual((result.code, result.rule_id), ("explicit_deny", variant.rule_id))
        changed = self.edit(variant.rule_id, 1, decision="allow", fee=FEE, eta_days=3)
        result = evaluate_delivery(self.variant, PIN)
        self.assertEqual((result.eligible, result.fee, result.eta_days, result.rule_revision),
                         (True, FEE, 3, changed.result_revision))

    def test_ambiguous_category_fails_closed_not_store_fallback(self):
        self.save()
        self.save(scope="category", target_reference="parent")
        self.save(scope="category", target_reference="synthetic-chair-category")
        result = evaluate_delivery(self.variant, PIN)
        self.assertEqual((result.eligible, result.code), (False, "ambiguous_category"))
        self.save(scope="product", target_reference="synthetic-chair")
        self.assertTrue(evaluate_delivery(self.variant, PIN).eligible)

    def test_unpublished_unknown_and_method_unavailable(self):
        self.save()
        for variant in (self.draft_variant, 987654, -1, True, "1"):
            self.assertEqual(evaluate_delivery(variant, PIN).code, "variant_unavailable")
        self.assertEqual(evaluate_delivery(self.variant, PIN, method="pickup").code, "method_unavailable")
        publish(self.owner, self.product, action="product.withdraw")
        self.assertEqual(evaluate_delivery(self.variant, PIN).code, "variant_unavailable")

    def test_existing_rule_duplicate_and_replay_conflict(self):
        key = uuid.uuid4()
        first = self.save(operation_id=key)
        self.assertEqual(self.save(operation_id=key).pk, first.pk)
        with self.assertRaises(CatalogueConflict):
            self.save(operation_id=key, eta_days=4)
        with self.assertRaises(CatalogueConflict):
            self.save()
        edit_key = uuid.uuid4()
        second = self.edit(first.rule_id, 1, operation_id=edit_key)
        self.assertEqual(self.edit(first.rule_id, 1, operation_id=edit_key).pk, second.pk)
        with self.assertRaises(CatalogueConflict):
            self.edit(first.rule_id, 1)
        self.assertEqual(DeliveryRule.objects.count(), 1)
        self.assertEqual(DeliveryRuleChange.objects.count(), 2)
        self.assertIsNone(first.before)
        self.assertEqual(second.before, first.after)
        self.assertEqual(second.after["decision"], "deny")
        self.assertEqual(DeliveryRule.objects.get(pk=first.rule_id).revision, 2)
        self.assertEqual(self.save(operation_id=key).after["decision"], "allow")

    def test_owner_only_direct_service_and_revoked_membership(self):
        for user in (self.staff.user, self.other_user):
            with self.assertRaises(PermissionDenied):
                self.save(user=user)
        self.owner.active = False
        self.owner.save(update_fields=["active"])
        with self.assertRaises(PermissionDenied):
            self.save()
        self.assertFalse(DeliveryRule.objects.exists())

    def test_reject_bad_rule_inputs_and_terms_without_changes(self):
        for fields in (
            {"scope": "pickup"}, {"scope": "product", "target_reference": "missing"},
            {"scope": "variant", "target_reference": "chair-01"},
            {"target_reference": "unexpected"}, {"pin": "01234*"},
            {"fee": None}, {"fee": Decimal("-1.00")}, {"fee": Decimal("1.001")},
            {"fee": 10}, {"eta_days": None}, {"eta_days": -1}, {"eta_days": True},
            {"decision": "deny"}, {"reason": ""}, {"expected_revision": True},
        ):
            with self.subTest(fields=fields), self.assertRaises(CatalogueInvalid):
                self.save(**fields)
        self.assertFalse(DeliveryRule.objects.exists())
        self.assertFalse(DeliveryRuleChange.objects.exists())

    def test_database_constraints_reject_invalid_scope_pin_terms_and_duplicate(self):
        change = self.save()
        rule = DeliveryRule.objects.get(pk=change.rule_id)
        for fields in (
            {"pin": "01234*"}, {"scope": "category"}, {"fee": None},
            {"decision": "deny"}, {"revision": 0}, {"eta_days": 366},
        ):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                DeliveryRule.objects.filter(pk=rule.pk).update(**fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            DeliveryRule.objects.create(store=self.store, scope="store", pin=PIN,
                                        decision="deny", fee=None, eta_days=None)
        self.assertTrue(evaluate_delivery(self.variant, PIN).eligible)


    def test_rule_reference_preserves_category_identity(self):
        category = run(self.owner, "category.create", name="Rule-only category", slug="rule-only", parent="").target_id
        self.save(scope="category", target_reference="rule-only")
        with self.assertRaises(CatalogueConflict):
            run(self.owner, "category.delete", category, revision_of(Category, category), confirm="on")
        self.assertTrue(Category.objects.filter(pk=category).exists())
        self.assertEqual(DeliveryRule.objects.get().category_id, category)

    def test_http_owner_manual_editor_create_edit_history_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner.user)
        url = reverse("merchant-delivery-create")
        self.assertContains(client.get(reverse("merchant-entry")), "Delivery PIN rules")
        self.assertContains(client.get(url), "Save PIN rule")
        data = {"operation_id": str(uuid.uuid4()), "expected_revision": "0", "scope": "store",
                "target_reference": "", "pin": PIN, "decision": "allow",
                "fee": "12.50", "eta_days": "2", "reason": "Synthetic test"}
        self.assertEqual(client.post(url, data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(url, {**data, "actor": self.staff.pk}).status_code, 400)
        self.assertEqual(client.post(url, {**data, "pin": "12*"}).status_code, 400)
        self.assertEqual(client.post(url, data).status_code, 302)
        rule = DeliveryRule.objects.get()
        self.assertContains(client.get(reverse("merchant-delivery")), PIN)
        history = reverse("merchant-delivery-history", args=[rule.pk])
        self.assertContains(client.get(history), "Synthetic test")
        edit = reverse("merchant-delivery-edit", args=[rule.pk])
        self.assertContains(client.get(edit), PIN)
        update = {"operation_id": str(uuid.uuid4()), "expected_revision": "1",
                  "decision": "deny", "fee": "", "eta_days": "", "reason": "Explicit deny",
                  "csrfmiddlewaretoken": data["csrfmiddlewaretoken"]}
        self.assertEqual(client.post(edit, {**update, "pin": "012346"}).status_code, 400)
        self.assertEqual(client.post(edit, update).status_code, 302)
        self.assertEqual(client.post(edit, update).status_code, 302)
        self.assertEqual(DeliveryRuleChange.objects.count(), 2)
        self.assertEqual(evaluate_delivery(self.variant, PIN).code, "explicit_deny")
        self.assertContains(client.get(history), "Explicit deny")

    def test_staff_direct_route_denied_and_no_bulk_or_pickup_command(self):
        rule = self.save().rule_id
        self.client.force_login(self.staff.user)
        for url in (reverse("merchant-delivery"), reverse("merchant-delivery-create"),
                    reverse("merchant-delivery-edit", args=[rule]),
                    reverse("merchant-delivery-history", args=[rule])):
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url).status_code, 403 if "edit/" in url or "add/" in url else 405)
        self.client.force_login(self.owner.user)
        for url in ("/merchant/catalogue/delivery/import/", "/merchant/catalogue/delivery/bulk/",
                    "/merchant/catalogue/delivery/pickup/"):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(DeliveryRule.objects.count(), 1)
        self.assertEqual(DeliveryRuleChange.objects.count(), 1)
