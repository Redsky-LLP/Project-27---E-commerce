import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import MerchantGrant, MerchantMembership, MerchantPermission, MerchantRole, MerchantStore
from accounts.services import change_staff_grant

from .models import AttributeDefinition, CatalogueChange, Category, Collection, Product, Variant
from .services import CatalogueConflict, CatalogueInvalid, execute_catalogue


def member_with_grants(store, username, role=MerchantRole.STAFF, permissions=()):
    user = get_user_model().objects.create_user(username=username)
    member = MerchantMembership.objects.create(store=store, user=user, role=role)
    for permission in permissions:
        MerchantGrant.objects.create(membership=member, permission=permission)
    return member


def payload(revision=0, **fields):
    return {"operation_id": str(uuid.uuid4()), "expected_revision": str(revision), **fields}


def create_category(user, name, slug, parent=""):
    return execute_catalogue(user, "category.create", None, payload(name=name, slug=slug, parent=parent))


class CatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic catalogue store")
        cls.owner = member_with_grants(
            cls.store, "synthetic-owner", MerchantRole.OWNER,
            (MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT, MerchantPermission.CATEGORY_MANAGE),
        )
        cls.staff = member_with_grants(
            cls.store, "synthetic-catalogue-staff",
            permissions=(MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATALOGUE_EDIT),
        )
        cls.viewer = member_with_grants(
            cls.store, "synthetic-viewer", permissions=(MerchantPermission.CATALOGUE_VIEW,),
        )

    def _run(self, action, target=None, revision=0, user=None, **fields):
        return execute_catalogue(user or self.owner.user, action, target, payload(revision, **fields))

    def _category(self, name, slug, parent=""):
        return create_category(self.owner.user, name, slug, parent).target_id

    def _product(self, title="Chair", slug="chair", category="", collections=(), attributes=None):
        return self._run(
            "product.create", title=title, slug=slug, description="Synthetic",
            category=category, collections=list(collections),
            attributes=json.dumps(attributes or {}),
        ).target_id

    def _variant(self, product, sku="CHAIR-1", attrs=None):
        return self._run(
            "variant.create", product=product, sku=sku, label="Synthetic variant",
            attributes=json.dumps(attrs or {}),
        ).target_id

    def _attribute(self, code, kind):
        return self._run("attribute.create", code=code, label=code.replace("_", " ").title(), kind=kind)

    def test_configurable_furniture_and_apparel_attributes(self):
        self._attribute("finish", "text")
        self._attribute("size", "text")
        self._attribute("width_cm", "decimal")
        self._attribute("seats", "integer")
        self._attribute("washable", "boolean")
        furniture = self._category("Furniture", "furniture")
        apparel = self._category("Apparel", "apparel")
        collection = self._run("collection.create", name="Demo range", slug="demo-range", category="").target_id
        chair = self._product(category=furniture, collections=[collection], attributes={"seats": 1})
        shirt = self._product("Shirt", "shirt", apparel, [collection], {"washable": True})
        walnut = self._variant(chair, " chair-walnut ", {"finish": "Walnut", "width_cm": "52.5000"})
        medium = self._variant(shirt, "shirt-m", {"size": "M"})
        self.assertEqual(Variant.objects.get(pk=walnut).attributes, {"finish": "Walnut", "width_cm": "52.5"})
        self.assertEqual(Variant.objects.get(pk=medium).attributes, {"size": "M"})
        self.assertEqual(Variant.objects.get(pk=walnut).sku, "CHAIR-WALNUT")
        self.assertEqual(Product.objects.get(pk=chair).state, "draft")
        self.assertEqual(Product.objects.get(pk=shirt).attributes, {"washable": True})
        self.assertEqual(Collection.objects.get(pk=collection).products.count(), 2)
        self.assertFalse(Variant.objects.filter(sellable=True).exists())
        self.assertEqual(AttributeDefinition.objects.count(), 5)

    def test_invalid_typed_attributes_leave_records_unchanged(self):
        self._attribute("seats", "integer")
        chair = self._product()
        for attrs in ({"seats": True}, {"seats": "2"}, {"unknown": "anything"}, ["invalid"]):
            with self.subTest(attrs=attrs), self.assertRaises(CatalogueInvalid):
                self._variant(chair, attrs=attrs)
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(CatalogueChange.objects.count(), 2)

    def test_normalized_sku_duplicate_across_products_rejected(self):
        chair = self._product()
        shirt = self._product("Shirt", "shirt")
        self._variant(chair, "chair-a")
        with self.assertRaisesMessage(CatalogueInvalid, "SKU already exists."):
            self._variant(shirt, " CHAIR-A ")
        self.assertEqual(Variant.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variant.objects.create(store=self.store, product_id=shirt, sku="CHAIR-A", label="Duplicate")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variant.objects.create(store=self.store, product_id=shirt, sku="chair-b", label="Non-normalized")
        self.assertEqual(Variant.objects.count(), 1)

    def test_category_move_preserves_stable_product_and_collection_links(self):
        furniture = self._category("Furniture", "furniture")
        storage = self._category("Storage", "storage", furniture)
        bedroom = self._category("Bedroom", "bedroom", furniture)
        wardrobes = self._category("Wardrobes", "wardrobes", storage)
        collection = self._run("collection.create", name="Storage range", slug="storage-range", category=wardrobes).target_id
        product = self._product(category=wardrobes, collections=[collection])
        change = self._run("category.edit", wardrobes, 1, name="Tall wardrobes", parent=bedroom)
        self.assertEqual(change.before["parent"], storage)
        self.assertEqual(change.after["parent"], bedroom)
        self.assertEqual(change.result_revision, 2)
        row = Category.objects.get(pk=wardrobes)
        self.assertEqual((row.parent_id, row.slug, row.name), (bedroom, "wardrobes", "Tall wardrobes"))
        self.assertEqual(Product.objects.get(pk=product).category_id, wardrobes)
        self.assertEqual(Collection.objects.get(pk=collection).category_id, wardrobes)
        self.assertEqual(Collection.objects.get(pk=collection).products.get().pk, product)

    def test_category_cycles_are_rejected_without_audit_or_revision_change(self):
        parent = self._category("Furniture", "furniture")
        child = self._category("Chairs", "chairs", parent)
        for candidate in (parent, child):
            with self.assertRaisesMessage(CatalogueInvalid, "cycle"):
                self._run("category.edit", parent, 1, name="Furniture", parent=candidate)
        root = Category.objects.get(pk=parent)
        self.assertIsNone(root.parent_id)
        self.assertEqual(root.revision, 1)
        self.assertEqual(CatalogueChange.objects.count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.filter(pk=parent).update(parent_id=parent)

    def test_category_delete_blocks_children_and_product_collection_references(self):
        root = self._category("Root", "root")
        child = self._category("Child", "child", root)
        self._product(category=child)
        collection_category = self._category("Range", "range")
        self._run("collection.create", name="Range", slug="range", category=collection_category)
        for category in (root, child, collection_category):
            with self.assertRaisesMessage(CatalogueConflict, "Category cannot be removed"):
                self._run("category.delete", category, 1, confirm="on")
        self.assertEqual(Category.objects.count(), 3)
        self.assertEqual(Product.objects.count(), 1)
        self.assertEqual(Collection.objects.count(), 1)

    def test_safe_category_removal_replays_original_receipt(self):
        category = self._category("Unused", "unused")
        data = payload(1, confirm="on")
        first = execute_catalogue(self.owner.user, "category.delete", category, data)
        retry = execute_catalogue(self.owner.user, "category.delete", category, data)
        self.assertEqual(first.pk, retry.pk)
        self.assertEqual(first.before["slug"], "unused")
        self.assertEqual(first.after, {})
        self.assertFalse(Category.objects.filter(pk=category).exists())
        self.assertEqual(CatalogueChange.objects.count(), 2)

    def test_create_retry_and_conflicting_payload(self):
        data = payload(name="Furniture", slug="furniture", parent="")
        first = execute_catalogue(self.owner.user, "category.create", None, data)
        retry = execute_catalogue(self.owner.user, "category.create", None, data)
        self.assertEqual(first.pk, retry.pk)
        with self.assertRaises(CatalogueConflict):
            execute_catalogue(self.owner.user, "category.create", None, {**data, "name": "Changed"})
        self.assertEqual(Category.objects.count(), 1)
        self.assertEqual(CatalogueChange.objects.count(), 1)

    def test_stale_product_revision_and_immutable_slug(self):
        product = self._product()
        updated = self._run("product.edit", product, 1, title="Edited chair", category="", collections=[], attributes="{}", description="")
        self.assertEqual(updated.result_revision, 2)
        with self.assertRaises(CatalogueConflict):
            self._run("product.edit", product, 1, title="Stale title", category="", collections=[], attributes="{}", description="")
        with self.assertRaises(CatalogueInvalid):
            self._run("product.edit", product, 2, title="Other", slug="other", category="", collections=[], attributes="{}", description="")
        row = Product.objects.get(pk=product)
        self.assertEqual((row.title, row.slug, row.revision), ("Edited chair", "chair", 2))

    def test_product_edit_allowed_then_revoked_on_same_staff_session(self):
        product = self._product()
        url = reverse("merchant-catalogue-edit", args=["product.edit", product])
        self.client.force_login(self.staff.user)
        data = payload(1, title="Edited by staff", category="", collections=[], attributes="{}", description="")
        result = self.client.post(url, data)
        self.assertEqual(result.status_code, 302)
        self.assertContains(self.client.get(result.url), "Change recorded")
        self.assertEqual(Product.objects.get(pk=product).title, "Edited by staff")
        change_staff_grant(
            self.owner.user, target_id=self.staff.pk, permission=MerchantPermission.CATALOGUE_EDIT,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, payload(2, title="Denied")).status_code, 403)
        self.assertEqual(Product.objects.get(pk=product).title, "Edited by staff")
        self.assertEqual(CatalogueChange.objects.count(), 2)

    def test_view_only_and_category_denials(self):
        product = self._product()
        self.client.force_login(self.viewer.user)
        self.assertContains(self.client.get(reverse("merchant-catalogue")), "Chair")
        self.assertEqual(self.client.post(
            reverse("merchant-catalogue-edit", args=["product.edit", product]),
            payload(1, title="Denied"),
        ).status_code, 403)
        self.client.force_login(self.staff.user)
        self.assertEqual(self.client.post(
            reverse("merchant-catalogue-create", args=["category.create"]),
            payload(name="Denied", slug="denied", parent=""),
        ).status_code, 403)
        with self.assertRaises(PermissionDenied):
            self._run("unknown", user=self.staff.user)
        self.assertEqual(Category.objects.count(), 0)
        self.assertEqual(Product.objects.get(pk=product).revision, 1)

    def test_write_requires_csrf_and_returns_field_errors(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner.user)
        url = reverse("merchant-catalogue-create", args=["category.create"])
        page = client.get(url)
        self.assertContains(page, "Create category")
        data = payload(name="Storage", slug="storage", parent="")
        self.assertEqual(client.post(url, data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        bad = client.post(url, {**data, "slug": "NOT OK"})
        self.assertContains(bad, "Correct the marked fields", status_code=400)
        self.assertEqual(Category.objects.count(), 0)
        saved = client.post(url, data)
        self.assertEqual(saved.status_code, 302)
        self.assertContains(client.get(saved.url), "Change recorded")
        self.assertEqual(Category.objects.count(), 1)

    def test_direct_state_price_fields_and_invalid_database_state_are_denied(self):
        product = self._product()
        variant = self._variant(product)
        with self.assertRaises(CatalogueInvalid):
            self._run("product.edit", product, 1, title="Attempt", state="published", category="", attributes="{}", collections=[])
        with self.assertRaises(CatalogueInvalid):
            self._run("variant.edit", variant, 1, sku="CHAIR-1", label="Attempt", regular_price="99", attributes="{}")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.filter(pk=product).update(state="invalid")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Variant.objects.filter(pk=variant).update(sellable=True)
        self.assertEqual(Product.objects.get(pk=product).state, "draft")
        self.assertFalse(Variant.objects.get(pk=variant).sellable)
        self.assertEqual(CatalogueChange.objects.count(), 2)


class CatalogueConcurrencyTests(TransactionTestCase):
    def test_competing_category_moves_cannot_create_cycle(self):
        store = MerchantStore.objects.create(pk=1, name="Synthetic store")
        permissions = (MerchantPermission.CATALOGUE_VIEW, MerchantPermission.CATEGORY_MANAGE)
        actors = [
            member_with_grants(store, "synthetic-a", permissions=permissions),
            member_with_grants(store, "synthetic-b", permissions=permissions),
        ]
        a = create_category(actors[0].user, "A", "a").target_id
        b = create_category(actors[1].user, "B", "b").target_id
        barrier = Barrier(2, timeout=10)

        def worker(inputs):
            user_id, target, parent, name = inputs
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                try:
                    execute_catalogue(user, "category.edit", target, payload(1, name=name, parent=parent))
                except CatalogueInvalid:
                    return "rejected"
                return "committed"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [
                (actors[0].user_id, a, b, "A"),
                (actors[1].user_id, b, a, "B"),
            ]))
        self.assertCountEqual(results, ["rejected", "committed"])
        parents = dict(Category.objects.values_list("pk", "parent_id"))
        self.assertTrue(
            parents == {a: None, b: a} or parents == {a: b, b: None},
        )
        self.assertEqual(CatalogueChange.objects.count(), 3)
