import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from accounts.services import change_staff_grant

from .models import Product, StockLedger, Variant
from .services import CatalogueConflict, CatalogueInvalid
from .stock_services import MAX_STOCK, adjust_stock, apply_import_opening
from .test_publication import create_draft, publish, run
from .tests import member_with_grants

VIEW = MerchantPermission.STOCK_VIEW
ADJUST = MerchantPermission.STOCK_ADJUST
OWNER_PERMISSIONS = (
    MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT,
    MerchantPermission.CATEGORY_MANAGE, MerchantPermission.CATALOGUE_PRICE,
    MerchantPermission.CATALOGUE_PUBLISH, VIEW, ADJUST,
)


def post(member, variant, delta, revision=0, reason="Synthetic stock correction", key=None):
    return adjust_stock(
        member.user, variant, operation_id=key or uuid.uuid4(),
        expected_revision=revision, delta=delta, reason=reason,
    )


class StockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic stock store")
        cls.owner = member_with_grants(cls.store, "synthetic-owner", MerchantRole.OWNER, OWNER_PERMISSIONS)
        cls.staff = member_with_grants(cls.store, "synthetic-stock-staff", permissions=(VIEW, ADJUST))
        cls.viewer = member_with_grants(cls.store, "synthetic-stock-viewer", permissions=(VIEW,))
        cls.adjust_without_view = member_with_grants(cls.store, "synthetic-adjust-only", permissions=(ADJUST,))
        cls.catalogue_only = member_with_grants(
            cls.store, "synthetic-catalogue-only",
            permissions=(MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT),
        )
        cls.product, cls.variant, cls.media = create_draft(cls.owner, price=False)

    def balance(self):
        return Variant.objects.values_list("on_hand", "stock_revision").get(pk=self.variant)

    def test_adjustment_persists_balance_actor_reason_and_reconciles(self):
        initial = Product.objects.get(pk=self.product).revision
        self.assertEqual(self.balance(), (0, 0))
        credit = post(self.staff, self.variant, 10)
        debit = post(self.staff, self.variant, -3, revision=1, reason="Synthetic damaged item")
        self.assertEqual(self.balance(), (7, 2))
        self.assertEqual((credit.quantity_before, credit.quantity_after), (0, 10))
        self.assertEqual((debit.quantity_before, debit.quantity_after), (10, 7))
        self.assertEqual(debit.actor_id, self.staff.pk)
        self.assertEqual(debit.reason, "Synthetic damaged item")
        self.assertIsNotNone(debit.recorded_at)
        self.assertEqual(sum(StockLedger.objects.values_list("delta", flat=True)), 7)
        self.assertEqual(Product.objects.get(pk=self.product).revision, initial)

    def test_reason_and_integer_delta_required(self):
        for delta, reason in ((0, "zero"), (True, "boolean"), ("3", "string"), (3, ""), (3, "  "), (3, "x" * 241), (3, "bad\x00data")):
            with self.subTest(delta=delta, reason=reason), self.assertRaises(CatalogueInvalid):
                post(self.staff, self.variant, delta, reason=reason)
        self.assertEqual(self.balance(), (0, 0))
        self.assertFalse(StockLedger.objects.exists())

    def test_negative_or_excess_stock_denied_without_ledger_mutation(self):
        post(self.staff, self.variant, 3)
        for delta in (-4, MAX_STOCK):
            with self.assertRaises(CatalogueConflict):
                post(self.staff, self.variant, delta, revision=1)
        self.assertEqual(self.balance(), (3, 1))
        self.assertEqual(StockLedger.objects.count(), 1)

    def test_explicit_grants_required_at_owning_service(self):
        for actor in (self.viewer, self.adjust_without_view, self.catalogue_only):
            with self.assertRaises(PermissionDenied):
                post(actor, self.variant, 4)
        self.assertEqual(self.balance(), (0, 0))
        self.assertFalse(StockLedger.objects.exists())

    def test_exact_retry_and_stale_or_changed_operation(self):
        key = uuid.uuid4()
        first = post(self.staff, self.variant, 10, key=key)
        post(self.staff, self.variant, -1, revision=1)
        self.assertEqual(post(self.staff, self.variant, 10, key=key).pk, first.pk)
        for params in ({"delta": 11, "key": key}, {"delta": 10, "key": key, "reason": "Other"}, {"delta": 10}):
            with self.assertRaises(CatalogueConflict):
                post(self.staff, self.variant, **params)
        self.assertEqual(self.balance(), (9, 2))
        self.assertEqual(StockLedger.objects.count(), 2)

    def test_stocked_sku_is_stable_and_catalogue_edit_preserves_balance(self):
        post(self.staff, self.variant, 4)
        with self.assertRaises(CatalogueConflict):
            run(self.owner, "variant.edit", self.variant, 1, sku="REASSIGNED", label="Changed", attributes="{}")
        run(self.owner, "variant.edit", self.variant, 1, sku="CHAIR-01", label="Updated", attributes="{}")
        self.assertEqual(self.balance(), (4, 1))
        self.assertEqual(Variant.objects.get(pk=self.variant).label, "Updated")

    def test_stock_adjustment_allowed_on_published_but_not_archived_product(self):
        run(self.owner, "variant.price", self.variant, 1, regular_price="200.00", sale_price="", reason="Synthetic price")
        publish(self.owner, self.product)
        post(self.staff, self.variant, 7)
        self.assertTrue(Variant.objects.get(pk=self.variant).sellable)
        publish(self.owner, self.product, action="product.archive")
        with self.assertRaises(CatalogueConflict):
            post(self.staff, self.variant, -1, revision=1)
        self.assertEqual(self.balance(), (7, 1))

    def test_database_checks_bound_and_ledger_arithmetic(self):
        event = post(self.staff, self.variant, 2)
        for amount in (-1, MAX_STOCK + 1):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Variant.objects.filter(pk=self.variant).update(on_hand=amount)
        for fields in ({"quantity_after": 3}, {"delta": 0}, {"reason": ""}, {"result_revision": 3}, {"kind": "import_opening"}):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                StockLedger.objects.filter(pk=event.pk).update(**fields)
        self.assertEqual(self.balance(), (2, 1))

    def test_import_opening_cannot_target_unrelated_variant(self):
        with self.assertRaises(CatalogueConflict):
            apply_import_opening(self.staff.user, 123456, self.variant)
        self.assertEqual(self.balance(), (0, 0))
        self.assertFalse(StockLedger.objects.exists())

    def test_http_adjustment_csrf_revoke_and_audit_view(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff.user)
        index = reverse("merchant-stock")
        history = reverse("merchant-stock-history", args=[self.variant])
        url = reverse("merchant-stock-adjust", args=[self.variant])
        self.assertContains(client.get(index), "CHAIR-01")
        self.assertContains(client.get(url), "Record adjustment")
        data = {"operation_id": str(uuid.uuid4()), "expected_revision": 0, "delta": 8, "reason": "Synthetic stocktake"}
        self.assertEqual(client.post(url, data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(url, {**data, "store": 1}).status_code, 400)
        self.assertEqual(client.post(url, data).status_code, 302)
        self.assertEqual(client.post(url, data).status_code, 302)
        self.assertContains(client.get(history), "Synthetic stocktake")
        self.assertContains(client.get(history), "synthetic-stock-staff")
        change_staff_grant(
            self.owner.user, target_id=self.staff.pk, permission=ADJUST,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(client.post(url, {**data, "expected_revision": 1, "operation_id": str(uuid.uuid4())}).status_code, 403)
        self.assertEqual(self.balance(), (8, 1))
        self.assertEqual(StockLedger.objects.count(), 1)
        self.client.force_login(self.viewer.user)
        self.assertContains(self.client.get(history), "Synthetic stocktake")
        self.assertNotContains(self.client.get(history), "Adjust stock")
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(self.catalogue_only.user)
        self.assertEqual(self.client.get(index).status_code, 403)
        self.assertEqual(self.client.get(history).status_code, 403)


class StockConcurrencyTests(TransactionTestCase):
    def test_competing_decrements_only_one_commits(self):
        store = MerchantStore.objects.create(pk=1, name="Synthetic stock concurrency")
        owner = member_with_grants(store, "synthetic-owner", MerchantRole.OWNER, OWNER_PERMISSIONS)
        _, variant_id, _ = create_draft(owner)
        post(owner, variant_id, 5)
        staff = [
            member_with_grants(store, username, permissions=(VIEW, ADJUST))
            for username in ("synthetic-stock-a", "synthetic-stock-b")
        ]
        barrier = Barrier(2, timeout=10)

        def worker(user_id):
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                try:
                    adjust_stock(
                        user, variant_id, operation_id=uuid.uuid4(), expected_revision=1,
                        delta=-4, reason="Synthetic concurrent adjustment",
                    )
                    return "committed"
                except CatalogueConflict:
                    return "conflict"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [member.user_id for member in staff]))
        self.assertCountEqual(results, ["committed", "conflict"])
        variant = Variant.objects.get(pk=variant_id)
        self.assertEqual((variant.on_hand, variant.stock_revision), (1, 2))
        self.assertEqual(StockLedger.objects.count(), 2)
        self.assertEqual(sum(StockLedger.objects.values_list("delta", flat=True)), 1)
