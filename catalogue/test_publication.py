import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from accounts.services import change_staff_grant

from .media import synthetic_image_path
from .models import CatalogueChange, Product, ProductMedia, ProductState, Variant
from .services import CatalogueConflict, CatalogueInvalid, execute_catalogue
from .tests import member_with_grants, payload

VIEW = MerchantPermission.CATALOGUE_VIEW
EDIT = MerchantPermission.CATALOGUE_EDIT
CATEGORY = MerchantPermission.CATEGORY_MANAGE
PRICE = MerchantPermission.CATALOGUE_PRICE
PUBLISH = MerchantPermission.CATALOGUE_PUBLISH


def run(member, action, target=None, revision=0, **data):
    return execute_catalogue(member.user, action, target, payload(revision, **data))


def create_draft(owner, *, title="Synthetic chair", slug="synthetic-chair", sku="CHAIR-01", key="chair.png",
                 attributes=None, variant_attrs=None, attach=True, price=True):
    category = run(
        owner, "category.create", name=title + " category", slug=slug + "-category", parent="",
    ).target_id
    product = run(
        owner, "product.create", title=title, slug=slug, description="Synthetic demonstration product.",
        category=category, collections=[], attributes=json.dumps(attributes or {}),
    ).target_id
    variant = run(
        owner, "variant.create", product=product, sku=sku, label="Demo variant",
        attributes=json.dumps(variant_attrs or {}),
    ).target_id
    if price:
        run(owner, "variant.price", variant, 1, regular_price="2400.00", sale_price="", reason="Synthetic price")
    media = None
    if attach:
        media = run(owner, "media.create", product=product, storage_key=key, alt_text=title + " illustration").target_id
    return product, variant, media


def revision_of(model, pk):
    return model.objects.values_list("revision", flat=True).get(pk=pk)


def publish(member, product, action="product.publish", revision=None):
    return run(
        member, action, product, revision_of(Product, product) if revision is None else revision,
        confirm="on", reason="Synthetic publication state",
    )


class PublicationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic publication store")
        cls.owner = member_with_grants(
            cls.store, "synthetic-owner", MerchantRole.OWNER, (VIEW, EDIT, CATEGORY, PRICE, PUBLISH),
        )
        cls.editor = member_with_grants(cls.store, "synthetic-editor", permissions=(VIEW, EDIT))
        cls.pricer = member_with_grants(cls.store, "synthetic-pricer", permissions=(VIEW, PRICE))
        cls.publisher = member_with_grants(cls.store, "synthetic-publisher", permissions=(VIEW, PUBLISH))
        cls.no_view = member_with_grants(cls.store, "synthetic-no-view")

    def test_price_precision_audit_parent_revision_and_exact_retry(self):
        product, variant, _ = create_draft(self.owner, price=False)
        parent_before = revision_of(Product, product)
        data = payload(1, regular_price="2400.10", sale_price="2000.00", reason="Synthetic approved amount")
        event = execute_catalogue(self.pricer.user, "variant.price", variant, data)
        retry = execute_catalogue(self.pricer.user, "variant.price", variant, data)
        self.assertEqual(event.pk, retry.pk)
        self.assertEqual(event.actor_id, self.pricer.pk)
        self.assertEqual(event.reason, "Synthetic approved amount")
        self.assertIsNone(event.before["regular_price"])
        self.assertEqual(event.after["regular_price"], "2400.10")
        self.assertEqual(event.after["sale_price"], "2000.00")
        self.assertEqual(event.after["price_revision"], 1)
        self.assertEqual(event.after["product_revision"], parent_before + 1)
        row = Variant.objects.get(pk=variant)
        self.assertEqual((row.regular_price, row.sale_price, row.currency, row.price_revision),
                         (Decimal("2400.10"), Decimal("2000.00"), "INR", 1))
        self.assertEqual(revision_of(Product, product), parent_before + 1)
        with self.assertRaises(CatalogueConflict):
            execute_catalogue(self.pricer.user, "variant.price", variant, {**data, "regular_price": "2401.10"})
        with self.assertRaises(CatalogueConflict):
            run(self.pricer, "variant.price", variant, 1, regular_price="50.00", sale_price="", reason="Stale")

    def test_invalid_fixed_point_and_sale_input_has_no_effect(self):
        product, variant, _ = create_draft(self.owner, price=False)
        before_count = CatalogueChange.objects.count()
        parent_revision = revision_of(Product, product)
        for regular, sale, reason in (
            ("0.00", "", "Zero"), ("-50", "", "Negative"),
            ("1.234", "", "Too precise"), ("100", "100", "Equal"),
            ("100", "110", "Higher"), ("100", "-1", "Negative proposed sale"),
            ("100", "", ""), ("NaN", "", "Invalid"),
        ):
            with self.subTest(regular=regular, sale=sale, reason=reason), self.assertRaises(CatalogueInvalid):
                run(self.pricer, "variant.price", variant, 1, regular_price=regular, sale_price=sale, reason=reason)
        row = Variant.objects.get(pk=variant)
        self.assertIsNone(row.regular_price)
        self.assertEqual(row.price_revision, 0)
        self.assertEqual(revision_of(Product, product), parent_revision)
        self.assertEqual(CatalogueChange.objects.count(), before_count)

    def test_database_rejects_invalid_prices_and_unpriced_eligibility(self):
        _, variant, _ = create_draft(self.owner, price=False)
        for values in (
            {"regular_price": Decimal("-1.00")},
            {"sale_price": Decimal("5.00")},
            {"regular_price": Decimal("10.00"), "sale_price": Decimal("10.00")},
            {"currency": "USD"},
            {"sellable": True},
            {"regular_price": Decimal("10.00"), "sellable": True},
        ):
            with self.subTest(values=values), self.assertRaises(IntegrityError), transaction.atomic():
                Variant.objects.filter(pk=variant).update(**values)
        self.assertIsNone(Variant.objects.get(pk=variant).regular_price)

    def test_publish_furniture_and_apparel_and_verify_image_links(self):
        run(self.owner, "attribute.create", code="finish", label="Finish", kind="text")
        run(self.owner, "attribute.create", code="size", label="Size", kind="text")
        chair, chair_variant, chair_media = create_draft(
            self.owner, attributes={"finish": "Walnut"}, variant_attrs={"finish": "Natural"},
        )
        shirt, shirt_variant, shirt_media = create_draft(
            self.owner, title="Synthetic shirt", slug="synthetic-shirt", sku="SHIRT-M", key="shirt.png",
            variant_attrs={"size": "M"},
        )
        collection = run(self.owner, "collection.create", name="Demo range", slug="demo-range", category="").target_id
        chair_obj = Product.objects.get(pk=chair)
        run(
            self.owner, "product.edit", chair, chair_obj.revision, title=chair_obj.title,
            description=chair_obj.description, category=chair_obj.category_id,
            collections=[collection], attributes=json.dumps(chair_obj.attributes),
        )
        self.client.force_login(self.publisher.user)
        for product, variant, image in ((chair, chair_variant, chair_media), (shirt, shirt_variant, shirt_media)):
            url = reverse("merchant-catalogue-edit", args=["product.publish", product])
            result = self.client.post(url, payload(
                revision_of(Product, product), confirm="on", reason="Synthetic publication",
            ))
            self.assertEqual(result.status_code, 302)
            self.assertContains(self.client.get(result.url), "State: draft")
            self.assertEqual(Product.objects.get(pk=product).state, ProductState.PUBLISHED)
            self.assertTrue(Variant.objects.get(pk=variant).sellable)
            image_url = reverse("merchant-catalogue-image", args=[image])
            self.assertContains(self.client.get(reverse("merchant-catalogue")), image_url)
            response = self.client.get(image_url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "image/png")
            self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(Variant.objects.get(pk=shirt_variant).attributes, {"size": "M"})
        self.assertEqual(Product.objects.get(pk=chair).collections.get().pk, collection)
        event = CatalogueChange.objects.filter(action="product.publish").first()
        self.assertEqual(event.actor_id, self.publisher.pk)
        self.assertFalse(event.before["variants"][0]["sellable"])
        self.assertTrue(event.after["variants"][0]["sellable"])
        self.client.logout()
        self.assertNotContains(self.client.get("/"), "Synthetic chair")
        self.assertEqual(self.client.get(reverse("merchant-catalogue-image", args=[chair_media])).status_code, 302)

    def test_publication_requires_category_variant_price_and_ready_media(self):
        product, variant, _ = create_draft(self.owner, attach=False, price=False)
        baseline = CatalogueChange.objects.count()
        with self.assertRaisesMessage(CatalogueInvalid, "valid regular price"):
            publish(self.publisher, product)
        self.assertEqual(CatalogueChange.objects.count(), baseline)
        run(self.pricer, "variant.price", variant, 1, regular_price="2400.00", sale_price="", reason="Synthetic amount")
        with self.assertRaisesMessage(CatalogueInvalid, "ready synthetic image"):
            publish(self.publisher, product)
        media = run(self.owner, "media.create", product=product, storage_key="chair.png", alt_text="Synthetic chair").target_id
        run(self.owner, "media.edit", media, 1, storage_key="chair.png", alt_text="Synthetic chair", status="retired")
        final_count = CatalogueChange.objects.count()
        with self.assertRaisesMessage(CatalogueInvalid, "ready synthetic image"):
            publish(self.publisher, product)
        self.assertEqual(Product.objects.get(pk=product).state, ProductState.DRAFT)
        self.assertFalse(Variant.objects.get(pk=variant).sellable)
        self.assertEqual(CatalogueChange.objects.count(), final_count)
        empty_product = run(
            self.owner, "product.create", title="Empty", slug="empty", description="Synthetic",
            category="", collections=[], attributes="{}",
        ).target_id
        with self.assertRaisesMessage(CatalogueInvalid, "category"):
            publish(self.publisher, empty_product)
        no_variant = run(
            self.owner, "product.create", title="No variant", slug="no-variant", description="Synthetic",
            category=Product.objects.get(pk=product).category_id, collections=[], attributes="{}",
        ).target_id
        with self.assertRaisesMessage(CatalogueInvalid, "at least one variant"):
            publish(self.publisher, no_variant)

    def test_price_and_publish_direct_denials_leave_price_and_state(self):
        product, variant, _ = create_draft(self.owner)
        old_price = Variant.objects.get(pk=variant).regular_price
        count = CatalogueChange.objects.count()
        self.client.force_login(self.editor.user)
        price_url = reverse("merchant-catalogue-edit", args=["variant.price", variant])
        pub_url = reverse("merchant-catalogue-edit", args=["product.publish", product])
        self.assertEqual(self.client.get(price_url).status_code, 403)
        self.assertEqual(self.client.post(price_url, payload(
            revision_of(Variant, variant), regular_price="1.00", sale_price="", reason="Denied",
        )).status_code, 403)
        self.assertEqual(self.client.get(pub_url).status_code, 403)
        self.assertEqual(self.client.post(pub_url, payload(
            revision_of(Product, product), confirm="on", reason="Denied",
        )).status_code, 403)
        self.assertEqual(Variant.objects.get(pk=variant).regular_price, old_price)
        self.assertEqual(Product.objects.get(pk=product).state, ProductState.DRAFT)
        self.assertEqual(CatalogueChange.objects.count(), count)

    def test_revoked_pricing_and_publication_grants_fail_on_existing_sessions(self):
        product, variant, _ = create_draft(self.owner, price=False)
        self.client.force_login(self.pricer.user)
        price_url = reverse("merchant-catalogue-edit", args=["variant.price", variant])
        self.assertEqual(self.client.post(price_url, payload(
            1, regular_price="200.00", sale_price="", reason="Synthetic authorized amount",
        )).status_code, 302)
        change_staff_grant(
            self.owner.user, target_id=self.pricer.pk, permission=PRICE,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.post(price_url, payload(
            2, regular_price="100.00", sale_price="", reason="Denied",
        )).status_code, 403)
        self.assertEqual(Variant.objects.get(pk=variant).regular_price, Decimal("200.00"))
        self.client.force_login(self.publisher.user)
        change_staff_grant(
            self.owner.user, target_id=self.publisher.pk, permission=PUBLISH,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.post(
            reverse("merchant-catalogue-edit", args=["product.publish", product]),
            payload(revision_of(Product, product), confirm="on", reason="Denied"),
        ).status_code, 403)
        self.assertEqual(Product.objects.get(pk=product).state, ProductState.DRAFT)

    def test_publication_replay_withdraw_archive_and_immutable_published_content(self):
        product, variant, media = create_draft(self.owner)
        data = payload(revision_of(Product, product), confirm="on", reason="Publish synthetic")
        first = execute_catalogue(self.publisher.user, "product.publish", product, data)
        retry = execute_catalogue(self.publisher.user, "product.publish", product, data)
        self.assertEqual(first.pk, retry.pk)
        with self.assertRaises(CatalogueConflict):
            run(self.pricer, "variant.price", variant, revision_of(Variant, variant),
                regular_price="30.00", sale_price="", reason="Published price denied")
        with self.assertRaises(CatalogueConflict):
            run(self.editor, "media.edit", media, revision_of(ProductMedia, media),
                storage_key="chair.png", alt_text="Changed", status="retired")
        withdraw = publish(self.publisher, product, "product.withdraw")
        self.assertEqual(withdraw.after["state"], "draft")
        self.assertFalse(Variant.objects.get(pk=variant).sellable)
        run(self.pricer, "variant.price", variant, revision_of(Variant, variant),
            regular_price="2500.00", sale_price="", reason="Draft correction")
        publish(self.publisher, product)
        archive = publish(self.publisher, product, "product.archive")
        self.assertEqual(archive.after["state"], "archived")
        self.assertFalse(Variant.objects.get(pk=variant).sellable)
        with self.assertRaises(CatalogueConflict):
            publish(self.publisher, product)
        self.assertEqual(Product.objects.get(pk=product).state, ProductState.ARCHIVED)

    def test_price_and_media_change_invalidate_older_publication_form(self):
        product, variant, media = create_draft(self.owner)
        old_revision = revision_of(Product, product)
        run(self.pricer, "variant.price", variant, revision_of(Variant, variant),
            regular_price="2600.00", sale_price="", reason="Revised synthetic price")
        with self.assertRaises(CatalogueConflict):
            publish(self.publisher, product, revision=old_revision)
        old_revision = revision_of(Product, product)
        run(self.editor, "media.edit", media, 1, storage_key="chair.png", alt_text="Updated alt text", status="ready")
        with self.assertRaises(CatalogueConflict):
            publish(self.publisher, product, revision=old_revision)
        self.assertEqual(Product.objects.get(pk=product).state, ProductState.DRAFT)
        self.assertFalse(Variant.objects.get(pk=variant).sellable)

    def test_media_is_allowlisted_scoped_and_retired_links_are_denied(self):
        product, _, media = create_draft(self.owner)
        for key in ("../../settings.py", "https://example.invalid/photo.png", "not-present.png", "chair.png"):
            with self.subTest(key=key), self.assertRaises(CatalogueInvalid):
                run(self.editor, "media.create", product=product, storage_key=key, alt_text="Denied")
        self.assertIsNone(synthetic_image_path("../../settings.py"))
        self.assertEqual(ProductMedia.objects.count(), 1)
        image = reverse("merchant-catalogue-image", args=[media])
        self.client.force_login(self.no_view.user)
        self.assertEqual(self.client.get(image).status_code, 403)
        self.client.force_login(self.editor.user)
        response = self.client.get(image)
        self.assertEqual(response.status_code, 200)
        # Exhaust the test client's streaming iterator so its normal response
        # cleanup preserves the enclosing TestCase database transaction.
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG\r\n\x1a\n"))
        run(self.editor, "media.edit", media, 1, storage_key="chair.png", alt_text="Synthetic", status="retired")
        self.assertEqual(self.client.get(image).status_code, 404)
        self.assertEqual(ProductMedia.objects.get(pk=media).status, "retired")

    def test_priced_sku_cannot_be_reassigned_by_catalogue_editor(self):
        _, variant, _ = create_draft(self.owner)
        before = Variant.objects.get(pk=variant)
        with self.assertRaises(CatalogueConflict):
            run(self.editor, "variant.edit", variant, before.revision, sku="OTHER-SKU", label="Attempt", attributes="{}")
        row = Variant.objects.get(pk=variant)
        self.assertEqual((row.sku, row.regular_price, row.revision), (before.sku, before.regular_price, before.revision))


class PublicationConcurrencyTests(TransactionTestCase):
    def test_price_change_and_publication_cannot_commit_against_same_draft(self):
        store = MerchantStore.objects.create(pk=1, name="Synthetic concurrency store")
        owner = member_with_grants(store, "synthetic-owner", MerchantRole.OWNER, (VIEW, EDIT, CATEGORY, PRICE, PUBLISH))
        pricer = member_with_grants(store, "synthetic-pricer", permissions=(VIEW, PRICE))
        publisher = member_with_grants(store, "synthetic-publisher", permissions=(VIEW, PUBLISH))
        product, variant, _ = create_draft(owner)
        product_revision = revision_of(Product, product)
        variant_revision = revision_of(Variant, variant)
        barrier = Barrier(2, timeout=10)

        def worker(inputs):
            user_id, action, target, data = inputs
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                try:
                    execute_catalogue(user, action, target, data)
                except CatalogueConflict:
                    return "conflict"
                return "committed"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [
                (pricer.user_id, "variant.price", variant,
                 payload(variant_revision, regular_price="2500.00", sale_price="", reason="Synthetic price update")),
                (publisher.user_id, "product.publish", product,
                 payload(product_revision, confirm="on", reason="Synthetic publish")),
            ]))
        self.assertCountEqual(results, ["committed", "conflict"])
        item = Product.objects.get(pk=product)
        row = Variant.objects.get(pk=variant)
        if item.state == ProductState.PUBLISHED:
            self.assertTrue(row.sellable)
            self.assertEqual(row.regular_price, Decimal("2400.00"))
        else:
            self.assertEqual(item.state, ProductState.DRAFT)
            self.assertFalse(row.sellable)
            self.assertEqual(row.regular_price, Decimal("2500.00"))
