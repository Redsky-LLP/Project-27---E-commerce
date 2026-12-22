"""BR-008: exact public SKU, configured details, guarded one-line session intent."""
import json
from decimal import Decimal

from django.test import Client, TestCase

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .models import CatalogueChange, StockLedger, Variant
from .public_detail import CART_INTENT_KEY
from .test_public_browse import storefront
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, publish, revision_of, run
from .test_stock import post
from .tests import member_with_grants


class PublicDetailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic detail store")
        cls.owner = member_with_grants(cls.store, "detail-owner", MerchantRole.OWNER, (
            VIEW, EDIT, CATEGORY, PRICE, PUBLISH,
            MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST,
        ))
        for code, label, kind in (
            ("material", "Material", "text"),
            ("seats", "Seats", "integer"),
            ("finish", "Finish", "text"),
            ("width_cm", "Width (cm)", "decimal"),
            ("washable", "Washable", "boolean"),
            ("warranty", "Warranty statement", "text"),
        ):
            run(cls.owner, "attribute.create", code=code, label=label, kind=kind)
        category = run(cls.owner, "category.create", name="Synthetic items", slug="items", parent="").target_id

        def product(title, slug, attributes, variants, *, key="chair.png", published=True):
            pk = run(cls.owner, "product.create", title=title, slug=slug,
                     description="Synthetic catalogue description.", category=category,
                     collections=[], attributes=json.dumps(attributes)).target_id
            ids = []
            for sku, label, regular, proposed_sale, attributes, quantity in variants:
                variant = run(cls.owner, "variant.create", product=pk, sku=sku, label=label,
                              attributes=json.dumps(attributes)).target_id
                run(cls.owner, "variant.price", variant, 1, regular_price=regular,
                    sale_price=proposed_sale, reason="Synthetic detail price")
                ids.append((variant, quantity))
            run(cls.owner, "media.create", product=pk, storage_key=key, alt_text=title + " illustration")
            if published:
                publish(cls.owner, pk)
                for variant, quantity in ids:
                    if quantity:
                        post(cls.owner, variant, quantity)
            return pk, [variant for variant, _ in ids]

        cls.chair, variants = product("Synthetic chair", "chair", {
            "material": "Synthetic wood <b>demo</b>", "seats": 1, "warranty": "Demo product warranty: 12 months",
        }, [
            ("CHAIR-NATURAL", "Natural finish", "2400.00", "1800.00",
             {"finish": "Natural", "width_cm": "52.5000", "warranty": "Demo variant warranty statement"}, 3),
            ("CHAIR-WALNUT", "Walnut finish", "2800.00", "", {"finish": "Walnut", "width_cm": "54"}, 0),
        ])
        cls.natural, cls.walnut = variants
        cls.shirt, variants = product("Synthetic shirt", "shirt", {"washable": True}, [
            ("SHIRT-M", "Medium", "500.00", "", {}, 2),
        ], key="shirt.png")
        cls.shirt_variant = variants[0]
        cls.draft, _ = product("Private draft", "draft-only", {}, [
            ("DRAFT-PRIVATE", "Private finish", "10.00", "", {}, 0),
        ], published=False)
        cls.archived, _ = product("Private archived product", "archive-only", {}, [
            ("ARCHIVE-PRIVATE", "Archived finish", "20.00", "", {}, 0),
        ])
        publish(cls.owner, cls.archived, action="product.archive")

    def detail(self, sku=None, slug="chair", client=None):
        return (client or self.client).get(storefront("product", slug), {} if sku is None else {"sku": sku})

    def add(self, sku=None, slug="chair", client=None, **extra):
        data = dict(extra)
        if sku is not None:
            data["sku"] = sku
        return (client or self.client).post(storefront("add-cart-intent", slug), data)

    def authoritative_state(self):
        return (
            CatalogueChange.objects.count(), StockLedger.objects.count(),
            list(Variant.objects.order_by("pk").values_list(
                "sku", "sellable", "regular_price", "sale_price", "price_revision",
                "on_hand", "stock_revision", "revision",
            )),
        )

    def test_detail_shows_configured_product_specs_photos_and_no_implicit_selection(self):
        response = self.detail()
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["selected"])
        self.assertContains(response, storefront("product-image", "chair", "chair.png"))
        self.assertContains(response, "Synthetic chair illustration")
        self.assertContains(response, "Synthetic catalogue description.")
        self.assertContains(response, "CHAIR-NATURAL")
        self.assertContains(response, "CHAIR-WALNUT")
        self.assertContains(response, storefront("product", "chair") + "?sku=CHAIR-NATURAL")
        self.assertContains(response, "Material")
        self.assertContains(response, "Synthetic wood &lt;b&gt;demo&lt;/b&gt;")
        self.assertNotContains(response, "<b>demo</b>")
        self.assertContains(response, "<dt>Seats</dt><dd>1</dd>")
        self.assertContains(response, "Demo product warranty: 12 months")
        self.assertNotContains(response, "Demo variant warranty statement")
        self.assertNotContains(response, "Add to cart")
        self.assertNotContains(response, "1800.00")
        self.assertNotIn(CART_INTENT_KEY, self.client.session)

    def test_switch_exact_sku_updates_price_stock_variant_spec_and_warranty(self):
        natural = self.detail("CHAIR-NATURAL")
        self.assertEqual(natural.context["selected"].pk, self.natural)
        self.assertEqual(natural.context["selected"].regular_price, Decimal("2400.00"))
        self.assertContains(natural, "<dt>SKU</dt><dd>CHAIR-NATURAL</dd>")
        self.assertContains(natural, "In stock · 3 available")
        self.assertContains(natural, "<dt>Width (cm)</dt><dd>52.5</dd>")
        self.assertContains(natural, "Demo variant warranty statement")
        self.assertContains(natural, 'name="sku" value="CHAIR-NATURAL"')
        self.assertContains(natural, '?sku=CHAIR-NATURAL" aria-current="true"')
        self.assertContains(natural, "Add to cart")
        self.assertNotContains(natural, "1800.00")
        walnut = self.detail("CHAIR-WALNUT")
        self.assertEqual(walnut.context["selected"].pk, self.walnut)
        self.assertEqual(walnut.context["selected"].regular_price, Decimal("2800.00"))
        self.assertContains(walnut, "<dt>SKU</dt><dd>CHAIR-WALNUT</dd>")
        self.assertContains(walnut, "<dt>Finish</dt><dd>Walnut</dd>")
        self.assertContains(walnut, "Out of stock")
        self.assertNotContains(walnut, "Add to cart")
        self.assertNotContains(walnut, "Demo variant warranty statement")

    def test_unconfigured_warranty_is_not_fabricated_and_boolean_is_readable(self):
        response = self.detail("SHIRT-M", "shirt")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<dt>Washable</dt><dd>Yes</dd>")
        self.assertContains(response, "Warranty information not provided.")
        self.assertNotContains(response, "No warranty")
        self.assertNotContains(response, "Demo product warranty")

    def test_invalid_get_selection_is_generic_and_never_echoes_foreign_or_private_sku(self):
        for sku in ("SHIRT-M", "DRAFT-PRIVATE", "ARCHIVE-PRIVATE", "X" * 65, "chair-natural", "<script>"):
            with self.subTest(sku=sku):
                response = self.detail(sku)
                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.context["selected"])
                self.assertContains(response, "Choose a valid variant for this product.")
                self.assertNotContains(response, sku)
                self.assertNotContains(response, "Add to cart")
        duplicate = self.client.get(storefront("product", "chair") + "?sku=CHAIR-NATURAL&sku=CHAIR-WALNUT")
        self.assertIsNone(duplicate.context["selected"])
        self.assertContains(duplicate, "Choose a valid variant for this product.")

    def test_valid_post_and_receipt_use_exact_sku_and_do_not_mutate_catalogue_or_stock(self):
        before = self.authoritative_state()
        response = self.add("CHAIR-NATURAL")
        self.assertRedirects(response, storefront("cart-intent"))
        self.assertEqual(self.client.session[CART_INTENT_KEY], {
            "product_slug": "chair", "sku": "CHAIR-NATURAL", "quantity": 1,
        })
        receipt = self.client.get(storefront("cart-intent"))
        self.assertEqual(receipt.context["selected"].pk, self.natural)
        self.assertContains(receipt, "CHAIR-NATURAL")
        self.assertContains(receipt, "2400.00")
        self.assertContains(receipt, "No reservation, quote, checkout or payment has been created.")
        self.assertIn("no-store", receipt["Cache-Control"])
        self.assertEqual(receipt["X-Robots-Tag"], "noindex, nofollow")
        self.assertEqual(self.authoritative_state(), before)

    def test_missing_malformed_duplicate_foreign_and_tampered_post_values_are_denied(self):
        cases = [
            {}, {"sku": ""}, {"sku": ["CHAIR-NATURAL", "CHAIR-WALNUT"]},
            {"sku": "SHIRT-M"}, {"sku": "DRAFT-PRIVATE"}, {"sku": "ARCHIVE-PRIVATE"},
            {"sku": "unknown"}, {"sku": "X" * 65},
            {"sku": "CHAIR-NATURAL", "quantity": 9999},
            {"sku": "CHAIR-NATURAL", "price": "0.01"},
            {"sku": "CHAIR-NATURAL", "store_id": 2},
        ]
        before = self.authoritative_state()
        for data in cases:
            with self.subTest(data=data):
                response = self.client.post(storefront("add-cart-intent", "chair"), data)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, 'role="alert"', status_code=400)
                self.assertNotContains(response, "DRAFT-PRIVATE", status_code=400)
                self.assertNotContains(response, "ARCHIVE-PRIVATE", status_code=400)
                self.assertNotIn(CART_INTENT_KEY, self.client.session)
        query_only = self.client.post(storefront("add-cart-intent", "chair") + "?sku=CHAIR-NATURAL", {})
        self.assertEqual(query_only.status_code, 400)
        self.assertNotIn(CART_INTENT_KEY, self.client.session)
        self.assertEqual(self.authoritative_state(), before)

    def test_sold_out_direct_post_and_stock_change_after_selection_are_denied(self):
        sold = self.add("CHAIR-WALNUT")
        self.assertEqual(sold.status_code, 409)
        self.assertContains(sold, "This variant is out of stock.", status_code=409)
        self.assertNotContains(sold, "Add to cart", status_code=409)
        self.assertNotIn(CART_INTENT_KEY, self.client.session)
        self.assertContains(self.detail("CHAIR-NATURAL"), "3 available")
        post(self.owner, self.natural, -3, revision=1)
        before = self.authoritative_state()
        denied = self.add("CHAIR-NATURAL")
        self.assertEqual(denied.status_code, 409)
        self.assertNotIn(CART_INTENT_KEY, self.client.session)
        self.assertEqual(self.authoritative_state(), before)

    def test_draft_archived_and_withdrawn_direct_detail_and_intent_are_hidden(self):
        for slug, title in (("draft-only", "Private draft"), ("archive-only", "Private archived product")):
            for method in ("GET", "POST"):
                with self.subTest(slug=slug, method=method):
                    result = self.detail(slug=slug) if method == "GET" else self.add("CHAIR-NATURAL", slug)
                    self.assertEqual(result.status_code, 404)
                    self.assertNotContains(result, title, status_code=404)
        self.client.force_login(self.owner.user)
        self.assertEqual(self.detail(slug="draft-only").status_code, 404)
        self.assertEqual(self.add("DRAFT-PRIVATE", "draft-only").status_code, 404)
        self.assertEqual(self.detail("CHAIR-NATURAL").status_code, 200)
        publish(self.owner, self.chair, action="product.withdraw")
        self.assertEqual(self.detail("CHAIR-NATURAL").status_code, 404)
        self.assertEqual(self.add("CHAIR-NATURAL").status_code, 404)
        self.assertNotIn(CART_INTENT_KEY, self.client.session)

    def test_intent_receipt_rechecks_publication_without_exposing_previous_private_sku(self):
        self.assertRedirects(self.add("CHAIR-NATURAL"), storefront("cart-intent"))
        publish(self.owner, self.chair, action="product.withdraw")
        receipt = self.client.get(storefront("cart-intent"))
        self.assertIsNone(receipt.context["selected"])
        self.assertContains(receipt, "Your saved selection is no longer available.")
        self.assertNotContains(receipt, "CHAIR-NATURAL")
        self.assertNotContains(receipt, "Synthetic chair")
        self.assertNotContains(receipt, "2400.00")

    def test_intent_receipt_rechecks_stock_and_price_after_real_owner_actions(self):
        self.assertRedirects(self.add("CHAIR-NATURAL"), storefront("cart-intent"))
        post(self.owner, self.natural, -3, revision=1)
        stale = self.client.get(storefront("cart-intent"))
        self.assertContains(stale, "Your saved selection is no longer available.")
        self.assertNotContains(stale, "CHAIR-NATURAL")
        post(self.owner, self.natural, 2, revision=2)
        publish(self.owner, self.chair, action="product.withdraw")
        run(self.owner, "variant.price", self.natural, revision_of(Variant, self.natural),
            regular_price="2600.00", sale_price="", reason="Synthetic updated regular price")
        publish(self.owner, self.chair)
        current = self.client.get(storefront("cart-intent"))
        self.assertContains(current, "2600.00")
        self.assertNotContains(current, "2400.00")
        self.assertContains(current, "In stock · 2 available")

    def test_session_isolation_repeat_replace_and_denied_attempt_preserves_prior_selection(self):
        self.assertRedirects(self.add("CHAIR-NATURAL"), storefront("cart-intent"))
        other = Client()
        empty = other.get(storefront("cart-intent"))
        self.assertContains(empty, "No variant has been selected yet.")
        self.assertNotContains(empty, "CHAIR-NATURAL")
        self.assertRedirects(self.add("CHAIR-NATURAL"), storefront("cart-intent"))
        self.assertEqual(self.client.session[CART_INTENT_KEY]["quantity"], 1)
        self.assertEqual(self.add("CHAIR-WALNUT").status_code, 409)
        self.assertEqual(self.client.session[CART_INTENT_KEY]["sku"], "CHAIR-NATURAL")
        self.assertRedirects(self.add("SHIRT-M", "shirt"), storefront("cart-intent"))
        self.assertEqual(self.client.session[CART_INTENT_KEY], {
            "product_slug": "shirt", "sku": "SHIRT-M", "quantity": 1,
        })
        self.assertNotIn(CART_INTENT_KEY, other.session)

    def test_intent_requires_post_and_csrf_but_guest_with_valid_token_can_submit(self):
        checked = Client(enforce_csrf_checks=True)
        detail = self.detail("CHAIR-NATURAL", client=checked)
        self.assertContains(detail, 'name="csrfmiddlewaretoken"')
        self.assertEqual(checked.get(storefront("add-cart-intent", "chair")).status_code, 405)
        self.assertEqual(self.add("CHAIR-NATURAL", client=checked).status_code, 403)
        token = checked.cookies["csrftoken"].value
        self.assertRedirects(
            self.add("CHAIR-NATURAL", client=checked, csrfmiddlewaretoken=token),
            storefront("cart-intent"),
        )
        self.assertEqual(checked.session[CART_INTENT_KEY]["sku"], "CHAIR-NATURAL")
        self.assertEqual(self.client.post(storefront("cart-intent"), {}).status_code, 405)
