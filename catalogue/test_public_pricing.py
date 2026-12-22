"""BR-033: scheduled fixed-point INR offer, exact SKU and safe fallback."""
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from accounts.services import change_staff_grant
from .models import CatalogueChange, Product, StockLedger, Variant
from .public_detail import CART_INTENT_KEY
from .public_pricing import with_display_prices
from .public_reads import public_variants
from .services import CatalogueConflict, CatalogueInvalid, execute_catalogue
from .test_public_browse import storefront
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, publish, revision_of, run
from .test_stock import post
from .tests import member_with_grants, payload


AT = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
START = AT - timedelta(hours=1)
END = AT + timedelta(hours=1)


def schedule(member, variant, start=START, end=END, reason="Synthetic sale window"):
    return run(
        member, "variant.sale_schedule", variant, revision_of(Variant, variant),
        sale_starts_at=start.isoformat() if start is not None else "",
        sale_ends_at=end.isoformat() if end is not None else "", reason=reason,
    )


class PublicPricingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic pricing store")
        cls.owner = member_with_grants(cls.store, "pricing-owner", MerchantRole.OWNER, (
            VIEW, EDIT, CATEGORY, PRICE, PUBLISH, MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST,
        ))
        cls.pricer = member_with_grants(cls.store, "pricing-staff", permissions=(VIEW, PRICE))
        cls.viewer = member_with_grants(cls.store, "pricing-viewer", permissions=(VIEW, EDIT))
        cls.category = run(cls.owner, "category.create", name="Furniture", slug="furniture", parent="").target_id
        cls.collection = run(cls.owner, "collection.create", name="Synthetic offers", slug="offers", category="").target_id

        def product(title, slug, variants, *, published=True):
            product_id = run(cls.owner, "product.create", title=title, slug=slug,
                             description="Synthetic price demonstration.", category=cls.category,
                             collections=[cls.collection], attributes="{}").target_id
            ids = []
            for sku, regular, sale, window in variants:
                variant = run(cls.owner, "variant.create", product=product_id, sku=sku,
                              label=sku + " finish", attributes="{}").target_id
                run(cls.owner, "variant.price", variant, 1, regular_price=regular,
                    sale_price=sale, reason="Synthetic proposed price")
                if window is not None:
                    schedule(cls.owner, variant, *window)
                ids.append(variant)
            run(cls.owner, "media.create", product=product_id, storage_key="chair.png", alt_text=title)
            if published:
                publish(cls.owner, product_id)
                for variant in ids:
                    post(cls.owner, variant, 2)
            return product_id, ids

        cls.chair, ids = product("Amber chair", "amber-chair", [
            ("AMBER-A", "2400.00", "1800.00", (START, END)),
            ("AMBER-B", "2200.00", "1000.00", None),  # P01 proposed only
        ])
        cls.active, cls.regular = ids
        cls.table, ids = product("Cedar table", "cedar-table", [
            ("CEDAR-A", "3000.00", "1800.00", (START, END)),
        ])
        cls.table_variant = ids[0]
        cls.future, _ = product("Future offer", "future-offer", [
            ("FUTURE-01", "5000.00", "700.00", (END, END + timedelta(hours=1))),
        ])
        cls.expired, _ = product("Expired offer", "expired-offer", [
            ("EXPIRED-01", "2500.00", "600.00", (START - timedelta(hours=1), START)),
        ])
        cls.hidden, ids = product("Hidden draft", "hidden-draft", [
            ("DRAFT-SALE", "10.00", "5.00", (START, END)),
        ], published=False)
        cls.hidden_variant = ids[0]
        cls.archived, _ = product("Hidden archived", "hidden-archived", [
            ("ARCHIVE-SALE", "11.00", "6.00", (START, END)),
        ])
        publish(cls.owner, cls.archived, action="product.archive")
        # Used for authorized configuration/edit/replay tests.
        cls.work, ids = product("Working draft", "working-draft", [
            ("WORK-01", "100.00", "80.00", None),
            ("WORK-REGULAR", "120.00", "", None),
        ], published=False)
        cls.work_variant, cls.no_sale_variant = ids

    def detail(self, slug, sku, at=AT):
        with patch("catalogue.public_pricing.pricing_instant", return_value=at):
            response = self.client.get(storefront("product", slug), {"sku": sku})
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return response

    def selected_markup(self, response):
        return response.content.decode().split('id="selected-variant"', 1)[1].split("</div>", 1)[0]

    def cards(self, at=AT, route="products", args=(), **filters):
        with patch("catalogue.public_pricing.pricing_instant", return_value=at):
            response = self.client.get(storefront(route, *args), filters)
        self.assertEqual(response.status_code, 200)
        return list(response.context["page"].object_list), response

    def test_exact_selected_sku_shows_both_prices_only_for_current_reduction(self):
        sale = self.detail("amber-chair", "AMBER-A")
        self.assertEqual(sale.context["selected"].effective_price, Decimal("1800.00"))
        self.assertTrue(sale.context["selected"].sale_is_active)
        self.assertIn("Sale price: ₹1800.00", self.selected_markup(sale))
        self.assertIn("Regular <s>₹2400.00</s>", self.selected_markup(sale))
        plain = self.detail("amber-chair", "AMBER-B")
        selected = plain.context["selected"]
        self.assertEqual(selected.effective_price, Decimal("2200.00"))
        self.assertFalse(selected.sale_is_active)
        self.assertIn("₹2200.00", self.selected_markup(plain))
        self.assertNotIn("<s>", self.selected_markup(plain))
        self.assertNotContains(plain, "1000.00")

    def test_start_inclusive_end_exclusive_using_one_explicit_instant(self):
        for at, effective, active in (
            (START - timedelta(microseconds=1), "2400.00", False),
            (START, "1800.00", True),
            (END - timedelta(microseconds=1), "1800.00", True),
            (END, "2400.00", False),
            (END + timedelta(seconds=1), "2400.00", False),
        ):
            with self.subTest(at=at):
                response = self.detail("amber-chair", "AMBER-A", at)
                selected = response.context["selected"]
                self.assertEqual(selected.effective_price, Decimal(effective))
                self.assertEqual(selected.sale_is_active, active)
                self.assertEqual("<s>" in self.selected_markup(response), active)
                if not active:
                    self.assertNotIn("1800.00", self.selected_markup(response))

    def test_future_and_expired_offer_fall_back_and_proposed_prices_stay_inactive(self):
        for slug, sku, effective, proposed in (
            ("future-offer", "FUTURE-01", "5000.00", "700.00"),
            ("expired-offer", "EXPIRED-01", "2500.00", "600.00"),
            ("amber-chair", "AMBER-B", "2200.00", "1000.00"),
        ):
            with self.subTest(sku=sku):
                response = self.detail(slug, sku)
                self.assertFalse(response.context["selected"].sale_is_active)
                self.assertEqual(response.context["selected"].effective_price, Decimal(effective))
                self.assertNotIn(proposed, self.selected_markup(response))
                self.assertNotIn("<s>", self.selected_markup(response))
        proposed = Variant.objects.get(pk=self.regular)
        self.assertEqual(proposed.sale_price, Decimal("1000.00"))
        self.assertIsNone(proposed.sale_starts_at)
        self.assertIsNone(proposed.sale_ends_at)

    def test_card_filter_sort_and_original_price_use_same_lowest_effective_sku(self):
        matching, response = self.cards(min_price="1800", max_price="1800", sort="price-asc")
        self.assertEqual([p.slug for p in matching], ["amber-chair", "cedar-table"])
        self.assertEqual(matching[0].card_price, Decimal("1800.00"))
        self.assertEqual(matching[0].card_regular_price, Decimal("2400.00"))
        self.assertTrue(matching[0].card_sale_active)
        self.assertContains(response, "From ₹1800.00")
        self.assertContains(response, "Regular <s>₹2400.00</s>")
        self.assertNotContains(response, "1000.00")
        with patch("catalogue.public_views.PAGE_SIZE", 1):
            second, _ = self.cards(min_price="1800", max_price="1800", sort="price-desc", page=2)
            self.assertEqual([p.slug for p in second], ["cedar-table"])
        for route, args in (("category", ("furniture",)), ("collection", ("offers",))):
            rows, _ = self.cards(route=route, args=args, max_price="1800")
            self.assertEqual([p.slug for p in rows], ["amber-chair", "cedar-table"])
        after, _ = self.cards(at=END, q="Amber", min_price="2200", max_price="2200")
        self.assertEqual([p.slug for p in after], ["amber-chair"])
        self.assertEqual(after[0].card_regular_price, Decimal("2200.00"))
        self.assertFalse(after[0].card_sale_active)
        no_match, _ = self.cards(at=END, q="Amber", max_price="1800")
        self.assertEqual(no_match, [])

    def test_intent_readback_recalculates_price_after_expiry_without_stock_or_quote(self):
        before = (CatalogueChange.objects.count(), StockLedger.objects.count())
        with patch("catalogue.public_pricing.pricing_instant", return_value=AT):
            self.assertRedirects(self.client.post(storefront("add-cart-intent", "amber-chair"), {"sku": "AMBER-A"}),
                                 storefront("cart-intent"))
            receipt = self.client.get(storefront("cart-intent"))
        self.assertContains(receipt, "Sale price: ₹1800.00")
        self.assertContains(receipt, "Regular <s>₹2400.00</s>")
        intent = {"product_slug": "amber-chair", "sku": "AMBER-A", "quantity": 1}
        self.assertEqual(self.client.session[CART_INTENT_KEY], intent)
        with patch("catalogue.public_pricing.pricing_instant", return_value=END):
            receipt = self.client.get(storefront("cart-intent"))
        self.assertContains(receipt, "Current unit price: ₹2400.00")
        self.assertNotContains(receipt, "1800.00")
        self.assertNotContains(receipt, "<s>")
        self.assertEqual(self.client.session[CART_INTENT_KEY], intent)
        self.assertEqual((CatalogueChange.objects.count(), StockLedger.objects.count()), before)

    def test_schedule_uses_existing_price_grant_draft_scope_local_time_and_audit(self):
        variant = Variant.objects.get(pk=self.work_variant)
        revision, price_revision = variant.revision, variant.price_revision
        parent_revision = revision_of(Product, self.work)
        url = reverse("merchant-catalogue-edit", args=["variant.sale_schedule", variant.pk])
        self.client.force_login(self.viewer.user)
        data = payload(revision, sale_starts_at="2026-12-22T17:30:00",
                       sale_ends_at="2026-12-22T18:30:00", reason="Synthetic timed offer")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(self.pricer.user)
        index = self.client.get(reverse("merchant-catalogue") + "?section=variants")
        self.assertContains(index, url)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        updated = Variant.objects.get(pk=variant.pk)
        self.assertEqual(updated.sale_starts_at, AT)
        self.assertEqual(updated.sale_ends_at, END)
        self.assertEqual(updated.price_revision, price_revision + 1)
        self.assertEqual(updated.revision, revision + 1)
        self.assertEqual(revision_of(Product, self.work), parent_revision + 1)
        event = CatalogueChange.objects.get(operation_id=data["operation_id"])
        self.assertEqual(event.actor_id, self.pricer.pk)
        self.assertEqual(event.reason, "Synthetic timed offer")
        self.assertIsNone(event.before["sale_starts_at"])
        self.assertEqual(datetime.fromisoformat(event.after["sale_starts_at"]), AT)
        self.assertEqual(event.after["price_revision"], price_revision + 1)
        self.assertContains(self.client.get(url), 'value="2026-12-22T17:30:00"')
        # Same grant is rechecked before replay, and no stale write can commit.
        self.assertEqual(execute_catalogue(self.pricer.user, "variant.sale_schedule", variant.pk, data).pk, event.pk)
        with self.assertRaises(CatalogueConflict):
            execute_catalogue(self.pricer.user, "variant.sale_schedule", variant.pk, {**data, "reason": "Different"})
        with self.assertRaises(CatalogueConflict):
            run(self.pricer, "variant.sale_schedule", variant.pk, revision,
                sale_starts_at="", sale_ends_at="", reason="Stale")
        change_staff_grant(self.owner.user, target_id=self.pricer.pk, permission=PRICE, enabled=False,
                           expected_revision=0, operation_id=uuid.uuid4())
        with self.assertRaises(PermissionDenied):
            execute_catalogue(self.pricer.user, "variant.sale_schedule", variant.pk, data)
        with self.assertRaises(CatalogueConflict):
            schedule(self.owner, self.active)

    def test_legacy_price_payload_fingerprint_and_retry_preserved_and_fresh_change_clears_schedule(self):
        revision = revision_of(Variant, self.work_variant)
        data = payload(revision, regular_price="100.00", sale_price="80.00", reason="Original price command")
        first = execute_catalogue(self.owner.user, "variant.price", self.work_variant, data)
        # P01 fingerprint algorithm and exact legacy form fields (no date keys).
        expected = hashlib.sha256(json.dumps(
            ["variant.price", self.work_variant, revision,
             {"regular_price": ["100.00"], "sale_price": ["80.00"], "reason": ["Original price command"]}],
            sort_keys=True, separators=(",", ":"),
        ).encode()).hexdigest()
        self.assertEqual(first.fingerprint, expected)
        schedule(self.owner, self.work_variant)
        self.assertEqual(execute_catalogue(self.owner.user, "variant.price", self.work_variant, data).pk, first.pk)
        self.assertEqual(Variant.objects.get(pk=self.work_variant).sale_starts_at, START)
        run(self.owner, "variant.price", self.work_variant, revision_of(Variant, self.work_variant),
            regular_price="100.00", sale_price="75.00", reason="Fresh price clears window")
        row = Variant.objects.get(pk=self.work_variant)
        self.assertEqual(row.sale_price, Decimal("75.00"))
        self.assertIsNone(row.sale_starts_at)
        self.assertIsNone(row.sale_ends_at)
        publish(self.owner, self.work)
        response = self.detail("working-draft", "WORK-01")
        self.assertFalse(response.context["selected"].sale_is_active)
        self.assertEqual(response.context["selected"].effective_price, Decimal("100.00"))

    def test_invalid_dates_missing_reason_and_unconfigured_sale_do_not_mutate(self):
        initial = Variant.objects.get(pk=self.work_variant)
        changes = CatalogueChange.objects.count()
        parent = revision_of(Product, self.work)
        cases = [
            (START.isoformat(), "", "One bound"),
            ("", END.isoformat(), "One bound"),
            (END.isoformat(), START.isoformat(), "Inverted"),
            (START.isoformat(), START.isoformat(), "Equal"),
            ("not-a-date", END.isoformat(), "Invalid"),
            (START.isoformat(), END.isoformat(), ""),
        ]
        for start, end, reason in cases:
            with self.subTest(start=start, end=end, reason=reason), self.assertRaises(CatalogueInvalid):
                run(self.owner, "variant.sale_schedule", initial.pk, initial.revision,
                    sale_starts_at=start, sale_ends_at=end, reason=reason)
        with self.assertRaises(CatalogueInvalid):
            schedule(self.owner, self.no_sale_variant)
        with self.assertRaises(CatalogueInvalid):
            run(self.owner, "variant.sale_schedule", initial.pk, initial.revision,
                sale_starts_at=START.isoformat(), sale_ends_at=END.isoformat(), reason="Forbidden amount", sale_price="1.00")
        self.assertEqual(CatalogueChange.objects.count(), changes)
        self.assertEqual(revision_of(Product, self.work), parent)
        row = Variant.objects.get(pk=initial.pk)
        self.assertEqual((row.revision, row.price_revision), (initial.revision, initial.price_revision))
        self.assertIsNone(row.sale_starts_at)
        self.assertIsNone(row.sale_ends_at)
        publish(self.owner, self.work)
        self.assertEqual(self.detail("working-draft", "WORK-01").context["selected"].effective_price, Decimal("100.00"))

    def test_clear_schedule_is_audited_and_does_not_delete_proposed_price(self):
        schedule(self.owner, self.work_variant)
        event = schedule(self.owner, self.work_variant, None, None, "Disable synthetic sale")
        self.assertIsNotNone(event.before["sale_starts_at"])
        self.assertIsNone(event.after["sale_starts_at"])
        self.assertIsNone(event.after["sale_ends_at"])
        self.assertEqual(event.after["sale_price"], "80.00")
        publish(self.owner, self.work)
        response = self.detail("working-draft", "WORK-01")
        self.assertEqual(response.context["selected"].effective_price, Decimal("100.00"))
        self.assertNotIn("<s>", self.selected_markup(response))

    def test_database_rejects_half_window_invalid_order_or_amount_and_missing_revision(self):
        initial = Variant.objects.get(pk=self.work_variant)
        for values in (
            {"sale_starts_at": START},
            {"sale_ends_at": END},
            {"sale_starts_at": END, "sale_ends_at": START},
            {"sale_starts_at": START, "sale_ends_at": START},
            {"sale_starts_at": START, "sale_ends_at": END, "sale_price": None},
            {"sale_starts_at": START, "sale_ends_at": END, "sale_price": Decimal("100.00")},
            {"sale_starts_at": START, "sale_ends_at": END, "price_revision": 0},
        ):
            with self.subTest(values=values), self.assertRaises(IntegrityError), transaction.atomic():
                Variant.objects.filter(pk=initial.pk).update(**values)
        unchanged = Variant.objects.get(pk=initial.pk)
        self.assertIsNone(unchanged.sale_starts_at)
        self.assertIsNone(unchanged.sale_ends_at)
        self.assertEqual(unchanged.sale_price, Decimal("80.00"))

    def test_actual_publication_controls_visibility_even_with_valid_schedule(self):
        rows, response = self.cards(max_price="12")
        self.assertEqual(rows, [])
        self.assertNotContains(response, "Hidden draft")
        self.assertNotContains(response, "Hidden archived")
        for slug, sku in (("hidden-draft", "DRAFT-SALE"), ("hidden-archived", "ARCHIVE-SALE")):
            with self.subTest(slug=slug):
                self.assertEqual(self.client.get(storefront("product", slug), {"sku": sku}).status_code, 404)
                self.assertEqual(self.client.get(storefront("product-image", slug, "chair.png")).status_code, 404)
                self.assertEqual(self.client.post(storefront("add-cart-intent", slug), {"sku": sku}).status_code, 404)
        publish(self.owner, self.chair, action="product.withdraw")
        rows, _ = self.cards(q="Amber")
        self.assertEqual(rows, [])
        self.assertEqual(self.client.get(storefront("product", "amber-chair")).status_code, 404)

    def test_pricing_query_requires_aware_instant_and_does_not_change_price_revision(self):
        variants = public_variants().filter(pk=self.active)
        current = Variant.objects.get(pk=self.active)
        with self.assertRaises(ValueError):
            with_display_prices(variants, at=AT.replace(tzinfo=None))
        active = with_display_prices(variants, at=AT).get()
        expired = with_display_prices(variants, at=END).get()
        self.assertTrue(active.sale_is_active)
        self.assertFalse(expired.sale_is_active)
        self.assertEqual(active.effective_price, Decimal("1800.00"))
        self.assertEqual(expired.effective_price, Decimal("2400.00"))
        self.assertEqual(Variant.objects.get(pk=self.active).price_revision, current.price_revision)
