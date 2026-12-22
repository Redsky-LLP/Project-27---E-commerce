"""Storefront BR-007: actual published catalogue reads, scoped filters and paging."""
import html
import re
from decimal import Decimal
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import TestCase

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from .models import CatalogueChange, StockLedger
from .test_public_browse import storefront
from .test_publication import CATEGORY, EDIT, PRICE, PUBLISH, VIEW, publish, run
from .test_stock import post
from .tests import member_with_grants


class PublicSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic search store")
        cls.owner = member_with_grants(cls.store, "search-owner", MerchantRole.OWNER, (
            VIEW, EDIT, CATEGORY, PRICE, PUBLISH,
            MerchantPermission.STOCK_VIEW, MerchantPermission.STOCK_ADJUST,
        ))

        def category(name, slug, parent=""):
            return run(cls.owner, "category.create", name=name, slug=slug, parent=parent).target_id

        def collection(name, slug):
            return run(cls.owner, "collection.create", name=name, slug=slug, category="").target_id

        root = category("Furniture", "furniture")
        chairs = category("Chairs", "chairs", root)
        tables = category("Tables", "tables", root)
        apparel = category("Apparel", "apparel")
        everyday = collection("Everyday", "everyday")
        clothing = collection("Clothing", "clothing")

        def add_product(title, slug, category_id, collection_id, variants, *,
                        description="Wood & linen", key="chair.png", published=True):
            product = run(
                cls.owner, "product.create", title=title, slug=slug,
                description=description, category=category_id,
                collections=[collection_id], attributes="{}",
            ).target_id
            ids = []
            for sku, label, regular, quantity in variants:
                variant = run(cls.owner, "variant.create", product=product,
                              sku=sku, label=label, attributes="{}").target_id
                run(cls.owner, "variant.price", variant, 1, regular_price=regular,
                    sale_price="", reason="Synthetic filter price")
                ids.append((variant, quantity))
            run(cls.owner, "media.create", product=product, storage_key=key, alt_text=title)
            if published:
                publish(cls.owner, product)
                for variant, quantity in ids:
                    if quantity:
                        post(cls.owner, variant, quantity)
            return product, [variant for variant, _ in ids]

        cls.amber_a, cls.amber_a_variants = add_product("Amber chair", "amber-a", chairs, everyday, [
            ("AMBER-A-LOW", "Natural finish", "1000.00", 0),
            ("AMBER-A-HIGH", "Walnut finish", "1800.00", 4),
        ])
        cls.amber_b, _ = add_product("Amber chair", "amber-b", chairs, everyday, [
            ("AMBER-B-M", "Natural finish", "1000.00", 3),
        ])
        cls.cedar, _ = add_product("Cedar table", "cedar", tables, everyday, [
            ("CEDAR-M", "Walnut finish", "1500.00", 2),
        ])
        cls.shirt, shirt_variants = add_product("Linen shirt", "linen-shirt", apparel, clothing, [
            ("LINEN-M", "Medium size", "500.00", 0),
        ], description="Washable apparel", key="shirt.png")
        cls.shirt_variant = shirt_variants[0]
        cls.draft, _ = add_product("Private chair", "private-chair", chairs, everyday, [
            ("PRIVATE-SECRET", "Hidden finish", "1.00", 0),
        ], published=False)
        cls.archived, _ = add_product("Archived chair", "archived-chair", chairs, everyday, [
            ("ARCHIVED-ONLY", "Hidden finish", "2.00", 0),
        ])
        publish(cls.owner, cls.archived, action="product.archive")

    def slugs(self, response):
        self.assertEqual(response.status_code, 200)
        return [item.slug for item in response.context["page"].object_list]

    def search(self, **params):
        return self.client.get(storefront("products"), params)

    def page_links(self, response, relation):
        return [html.unescape(href) for href in re.findall(
            r'<a rel="' + relation + r'" href="([^"]+)"', response.content.decode(),
        )]

    def test_search_title_description_public_sku_and_variant_label(self):
        self.assertEqual(self.slugs(self.search(q="  aMbEr  ")), ["amber-a", "amber-b"])
        self.assertEqual(self.slugs(self.search(q="Wood & linen")), ["amber-a", "amber-b", "cedar"])
        self.assertEqual(self.slugs(self.search(q="amber-a-high")), ["amber-a"])
        self.assertEqual(self.slugs(self.search(q="Walnut finish")), ["amber-a", "cedar"])
        # Two matching variants must not duplicate the product.
        self.assertEqual(self.slugs(self.search(q="AMBER-A")), ["amber-a"])
        self.assertContains(self.client.get(storefront("home")), 'name="q"')

    def test_draft_archived_and_withdrawn_are_excluded_even_from_sku_search(self):
        for query, slug in (("PRIVATE-SECRET", "private-chair"), ("ARCHIVED-ONLY", "archived-chair"),
                            ("Hidden finish", "private-chair")):
            with self.subTest(query=query):
                response = self.search(q=query)
                self.assertEqual(self.slugs(response), [])
                self.assertNotContains(response, storefront("product", slug))
        self.client.force_login(self.owner.user)
        self.assertEqual(self.slugs(self.search(q="PRIVATE-SECRET")), [])
        publish(self.owner, self.amber_a, action="product.withdraw")
        self.assertEqual(self.slugs(self.search(q="AMBER-A-HIGH")), [])
        self.assertNotContains(self.search(q="Wood & linen"), storefront("product", "amber-a"))

    def test_price_bounds_match_displayed_regular_starting_price(self):
        response = self.search(min_price="1000.00", max_price="1000")
        self.assertEqual(self.slugs(response), ["amber-a", "amber-b"])
        self.assertEqual(response.context["page"].object_list[0].card_price, Decimal("1000.00"))
        self.assertContains(response, "1000.00")
        self.assertEqual(self.slugs(self.search(min_price="1000.01", max_price="1500.00")), ["cedar"])
        self.assertEqual(self.slugs(self.search(min_price="1800.00")), [])
        self.assertEqual(self.slugs(self.search(max_price="0")), [])
        self.assertEqual(self.slugs(self.search(max_price="499.99")), [])

    def test_availability_is_product_wide_and_reflects_real_ledger_changes(self):
        self.assertEqual(self.slugs(self.search(availability="in-stock")), ["amber-a", "amber-b", "cedar"])
        self.assertEqual(self.slugs(self.search(availability="out-of-stock")), ["linen-shirt"])
        response = self.search(min_price="1000", max_price="1000", availability="in-stock")
        self.assertEqual(self.slugs(response), ["amber-a", "amber-b"])
        self.assertTrue(response.context["page"].object_list[0].card_in_stock)
        post(self.owner, self.shirt_variant, 2)
        self.assertEqual(self.slugs(self.search(availability="out-of-stock")), [])
        self.assertEqual(self.slugs(self.search(availability="in-stock")),
                         ["amber-a", "amber-b", "cedar", "linen-shirt"])

    def test_stable_both_price_sort_directions_with_ties(self):
        self.assertEqual(self.slugs(self.search(sort="price-asc")), ["linen-shirt", "amber-a", "amber-b", "cedar"])
        self.assertEqual(self.slugs(self.search(sort="price-desc")), ["cedar", "amber-a", "amber-b", "linen-shirt"])
        self.assertEqual(self.slugs(self.search(sort="name")), ["amber-a", "amber-b", "cedar", "linen-shirt"])

    def test_page_links_preserve_all_filters_and_ties_across_page_boundaries(self):
        selected = {"q": "Wood & linen", "min_price": "1000.00", "max_price": "1500.00",
                    "availability": "in-stock", "sort": "price-asc"}
        with patch("catalogue.public_views.PAGE_SIZE", 1):
            first = self.search(**selected)
            self.assertEqual(self.slugs(first), ["amber-a"])
            self.assertContains(first, "Page 1 of 3")
            next_link, = self.page_links(first, "next")
            query = parse_qs(urlsplit(next_link).query)
            self.assertEqual(query, {**{key: [value] for key, value in selected.items()}, "page": ["2"]})
            self.assertIn("%26", next_link)
            second = self.client.get(storefront("products") + next_link)
            self.assertEqual(self.slugs(second), ["amber-b"])
            self.assertEqual(second.context["filter_form"]["q"].value(), selected["q"])
            third = self.client.get(storefront("products") + self.page_links(second, "next")[0])
            self.assertEqual(self.slugs(third), ["cedar"])
            self.assertEqual(self.page_links(third, "next"), [])
            previous = self.client.get(storefront("products") + self.page_links(third, "prev")[0])
            self.assertEqual(self.slugs(previous), ["amber-b"])

    def test_category_and_collection_filters_keep_scope_and_both_page_parameters(self):
        self.assertEqual(self.slugs(self.client.get(storefront("category", "furniture"), {
            "q": "shirt",
        })), [])
        self.assertEqual(self.slugs(self.client.get(storefront("collection", "clothing"), {
            "q": "Amber",
        })), [])
        self.assertEqual(self.slugs(self.client.get(storefront("collection", "everyday"), {
            "min_price": "1000", "sort": "price-desc",
        })), ["cedar", "amber-a", "amber-b"])
        with patch("catalogue.public_views.PAGE_SIZE", 1):
            url = storefront("category", "furniture")
            initial = self.client.get(url, {"q": "Wood & linen", "sort": "price-desc"})
            self.assertEqual(self.slugs(initial), ["cedar"])
            next_links = [parse_qs(urlsplit(href).query) for href in self.page_links(initial, "next")]
            self.assertEqual(len(next_links), 2)
            self.assertIn({"child_page": ["2"], "page": ["1"], "q": ["Wood & linen"], "sort": ["price-desc"]}, next_links)
            self.assertIn({"page": ["2"], "child_page": ["1"], "q": ["Wood & linen"], "sort": ["price-desc"]}, next_links)
            both = self.client.get(url, {"q": "Wood & linen", "child_page": 2, "page": 2, "sort": "price-desc"})
            self.assertEqual(self.slugs(both), ["amber-a"])
            self.assertEqual(both.context["child_page"].number, 2)

    def test_no_match_has_actionable_empty_state_and_clear_link(self):
        response = self.search(q="not a match", min_price="100", availability="out-of-stock")
        self.assertEqual(self.slugs(response), [])
        self.assertContains(response, "No matching products")
        self.assertContains(response, "Try a different search or adjust your filters.")
        self.assertContains(response, f'href="{storefront("products")}">Clear filters')
        self.assertEqual(response.context["filter_form"]["q"].value(), "not a match")

    def test_malformed_repeated_or_oversized_filters_do_not_broaden_results(self):
        cases = [
            ({"q": "X" * 101}, "q"),
            ({"q": "bad\x00query"}, "q"),
            ({"min_price": "-1"}, "min_price"),
            ({"max_price": "NaN"}, "max_price"),
            ({"min_price": "1e999999999"}, "min_price"),
            ({"max_price": "10000000000.00"}, "max_price"),
            ({"min_price": "1.001"}, "min_price"),
            ({"min_price": "1000", "max_price": "999.99"}, "max_price"),
            ({"sort": "raw_sql"}, "sort"),
            ({"availability": "private"}, "availability"),
        ]
        for query, field in cases:
            with self.subTest(query=query):
                response = self.search(**query)
                self.assertEqual(self.slugs(response), [])
                self.assertIn(field, response.context["filter_form"].errors)
                self.assertContains(response, "Correct the highlighted filters")
                self.assertEqual(self.page_links(response, "next"), [])
        duplicate = self.client.get(storefront("products") + "?q=Amber&q=Cedar")
        self.assertEqual(self.slugs(duplicate), [])
        self.assertContains(duplicate, "Supply this filter only once.")
        self.assertNotContains(self.search(q="X" * 101), "X" * 101)

    def test_html_escaping_unknown_inputs_and_bounded_page_numbers(self):
        injected = "<script>alert(1)</script>"
        response = self.search(q=injected)
        self.assertEqual(self.slugs(response), [])
        self.assertNotContains(response, injected)
        self.assertContains(response, "&lt;script&gt;")
        with patch("catalogue.public_views.PAGE_SIZE", 2):
            response = self.search(page="9" * 30, size=99999, store=987, private=1)
            self.assertEqual(self.slugs(response), ["amber-a", "amber-b"])
            self.assertEqual(response.context["page"].paginator.per_page, 2)
            link, = self.page_links(response, "next")
            self.assertEqual(parse_qs(urlsplit(link).query), {"page": ["2"]})
            self.assertEqual(self.slugs(self.search(page=99)), ["cedar", "linen-shirt"])
            duplicate = self.client.get(storefront("products") + "?page=2&page=2")
            self.assertEqual(duplicate.context["page"].number, 1)

    def test_search_is_read_only_and_never_cached(self):
        before = (CatalogueChange.objects.count(), StockLedger.objects.count())
        response = self.search(q="Amber", sort="price-desc", availability="in-stock")
        self.assertEqual(self.slugs(response), ["amber-a", "amber-b"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.post(storefront("products"), {"q": "Amber"}).status_code, 405)
        self.assertEqual((CatalogueChange.objects.count(), StockLedger.objects.count()), before)
