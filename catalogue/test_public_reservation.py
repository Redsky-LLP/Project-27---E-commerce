"""P03_08: actual stock commitments, ownership, availability and expiry."""
import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.core.management import call_command
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from . import test_public_cart as cart_fixtures
from . import test_public_quote as quote_fixtures
from .cart_services import session_binding
from .delivery_services import save_delivery_rule
from .models import (ReservationMovement, ShopCartLine, ShopQuote, ShopReservation,
                     ShopReservationCommand, ShopReservationLine, StockLedger, Variant)
from .public_browse import product_cards
from .reservation_services import (HOLD_LIFETIME, expire_due_reservations, expire_reservation,
                                   reservation_command)
from .services import CatalogueConflict
from .test_public_browse import storefront
from .test_publication import publish
from .test_stock import post


class ReservationFixture:
    rule = cart_fixtures.PublicCartTests.rule
    page = cart_fixtures.PublicCartTests.page
    add = cart_fixtures.PublicCartTests.add
    change = cart_fixtures.PublicCartTests.change
    two_items = cart_fixtures.PublicCartTests.two_items
    stock = cart_fixtures.PublicCartTests.stock
    ready = quote_fixtures.PublicQuoteTests.ready
    fields = quote_fixtures.PublicQuoteTests.fields
    submit = quote_fixtures.PublicQuoteTests.submit
    issue = quote_fixtures.PublicQuoteTests.issue
    confirmed = quote_fixtures.PublicQuoteTests.confirmed

    def reserve_fields(self, client=None):
        quote = self.page(client).context["quote"]
        return {"action": "reserve", "reference": str(quote.reference), "revision": str(quote.version),
                "operation_id": str(uuid.uuid4())}

    def release_fields(self, client=None):
        hold = self.page(client).context["active_reservation"]
        return {"action": "release", "reference": str(hold.reference), "revision": str(hold.revision),
                "operation_id": str(uuid.uuid4())}

    def command(self, fields, client=None):
        return (client or self.client).post(storefront("cart-reservation"), fields)

    def reserve(self):
        self.ready()
        self.confirmed()
        self.assertEqual(self.command(self.reserve_fields()).status_code, 302)
        return ShopReservation.objects.latest("pk")

    def balance(self, key=None):
        variant = Variant.objects.get(pk=key or self.first)
        return variant.on_hand, variant.reserved, variant.available_quantity


class PublicReservationTests(ReservationFixture, TestCase):
    @classmethod
    def setUpTestData(cls):
        cart_fixtures.PublicCartTests.setUpTestData.__func__(cls)

    def test_hold_protects_quantity_without_physical_ledger_change(self):
        before = self.stock()
        hold = self.reserve()
        self.assertEqual((hold.state, hold.revision), ("active", 1))
        self.assertEqual(hold.quote.cart_id, hold.cart_id)
        self.assertGreater(hold.expires_at, hold.created_at)
        self.assertLessEqual(hold.expires_at - hold.created_at, HOLD_LIFETIME)
        self.assertLessEqual(hold.expires_at, hold.quote.expires_at)
        self.assertEqual(self.balance(), (3, 1, 2))
        self.assertEqual(self.stock(), before)
        movement = ReservationMovement.objects.get()
        self.assertEqual((movement.delta, movement.revision, movement.reserved_before, movement.reserved_after),
                         (1, 1, 0, 1))
        self.assertContains(self.page(), "Stock reserved for this cart")
        self.assertNotContains(self.page(), "Confirm this quote")
        self.assertNotContains(self.page(), "Check all items")

    def test_multiline_hold_is_atomic_and_movements_reconcile(self):
        self.rule()
        self.two_items()
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        self.confirmed()
        self.assertEqual(self.command(self.reserve_fields()).status_code, 302)
        self.assertEqual(self.balance(), (3, 1, 2))
        self.assertEqual(self.balance(self.second), (3, 1, 2))
        self.assertEqual(ShopReservationLine.objects.count(), 2)
        self.assertEqual(ReservationMovement.objects.count(), 2)
        self.assertEqual(self.command(self.release_fields()).status_code, 302)
        self.assertEqual(self.balance(), (3, 0, 3))
        self.assertEqual(self.balance(self.second), (3, 0, 3))
        self.assertEqual(ReservationMovement.objects.count(), 4)

    def test_multiline_stale_stock_denial_has_no_partial_hold(self):
        self.rule()
        self.two_items()
        self.change("delivery", pin="012345")
        self.confirmed()
        form = self.reserve_fields()
        variant = Variant.objects.get(pk=self.second)
        post(self.owner, self.second, -3, revision=variant.stock_revision)
        self.assertEqual(self.command(form).status_code, 409)
        self.assertEqual(self.balance(), (3, 0, 3))
        self.assertEqual(self.balance(self.second), (0, 0, 0))
        self.assertEqual(ShopReservation.objects.count(), 0)
        self.assertEqual(ReservationMovement.objects.count(), 0)

    def test_unconfirmed_and_tampered_quote_are_blocked(self):
        self.ready()
        self.issue()
        self.assertEqual(self.command(self.reserve_fields()).status_code, 409)
        self.assertEqual(self.submit("confirm").status_code, 302)
        fields = self.reserve_fields()
        self.assertEqual(self.command({**fields, "quantity": "3"}).status_code, 400)
        self.assertEqual(self.command({**fields, "total": "0.01"}).status_code, 400)
        self.assertEqual(self.command({**fields, "reference": str(uuid.uuid4())}).status_code, 409)
        self.assertEqual(self.command({**fields, "revision": "0"}).status_code, 400)
        self.assertEqual(ShopReservation.objects.count(), 0)
        self.assertEqual(self.balance(), (3, 0, 3))

    def test_exact_hold_replay_and_different_key_do_not_duplicate(self):
        self.ready()
        self.confirmed()
        fields = self.reserve_fields()
        self.assertEqual(self.command(fields).status_code, 302)
        self.assertEqual(self.command(fields).status_code, 302)
        self.assertEqual(self.command({**fields, "reference": str(uuid.uuid4())}).status_code, 409)
        self.assertEqual(self.command({**fields, "operation_id": str(uuid.uuid4())}).status_code, 409)
        self.assertEqual(ShopReservation.objects.count(), 1)
        self.assertEqual(ShopReservationCommand.objects.count(), 1)
        self.assertEqual(ReservationMovement.objects.count(), 1)
        self.assertEqual(self.balance(), (3, 1, 2))

    def test_release_replay_and_old_quote_cannot_hold_again(self):
        self.ready()
        self.confirmed()
        old = self.reserve_fields()
        self.command(old)
        fields = self.release_fields()
        self.assertEqual(self.command(fields).status_code, 302)
        self.assertEqual(self.command(fields).status_code, 302)
        self.assertEqual(self.command({**fields, "operation_id": str(uuid.uuid4())}).status_code, 409)
        self.assertEqual(self.command(old).status_code, 302)  # prior receipt only
        self.assertEqual(self.command({**old, "operation_id": str(uuid.uuid4())}).status_code, 409)
        hold = ShopReservation.objects.get()
        self.assertEqual((hold.state, hold.revision), ("released", 2))
        self.assertEqual(self.balance(), (3, 0, 3))
        self.assertEqual(ReservationMovement.objects.count(), 2)
        self.assertTrue(self.page().context["quote_stale"])
        quote = self.issue()
        self.assertEqual(quote.version, 2)
        self.assertEqual(self.submit("confirm").status_code, 302)
        self.assertEqual(self.command(self.reserve_fields()).status_code, 302)
        self.assertEqual(ShopReservation.objects.count(), 2)

    def test_expiry_at_exact_boundary_and_replay_release_once(self):
        hold = self.reserve()
        before = self.stock()
        with patch("catalogue.reservation_services.reservation_now", return_value=hold.expires_at-timedelta(microseconds=1)):
            with self.assertRaises(CatalogueConflict):
                expire_reservation(hold.reference, expected_revision=1)
            self.assertEqual(expire_due_reservations(), 0)
        self.assertEqual(self.balance(), (3, 1, 2))
        with patch("catalogue.reservation_services.reservation_now", return_value=hold.expires_at):
            first = expire_reservation(hold.reference, expected_revision=1)
            replay = expire_reservation(hold.reference, expected_revision=1)
            self.assertEqual((first.pk, first.state, first.revision), (replay.pk, "expired", 2))
            self.assertEqual(expire_due_reservations(), 0)
        self.assertEqual(self.balance(), (3, 0, 3))
        self.assertEqual(list(ReservationMovement.objects.order_by("revision").values_list("delta", flat=True)), [1, -1])
        self.assertEqual(self.stock(), before)

    def test_expiry_worker_is_bounded_and_repeatable(self):
        hold = self.reserve()
        with patch("catalogue.reservation_services.reservation_now", return_value=hold.expires_at):
            out = io.StringIO()
            call_command("expire_shop_reservations", limit=1, stdout=out)
            self.assertIn("reservations_expired=1", out.getvalue())
            out = io.StringIO()
            call_command("expire_shop_reservations", limit=1, stdout=out)
            self.assertIn("reservations_expired=0", out.getvalue())
        self.assertEqual(self.balance(), (3, 0, 3))
        self.assertEqual(ReservationMovement.objects.count(), 2)

    def test_overdue_hold_still_protected_until_guarded_transition(self):
        hold = self.reserve()
        fields = self.release_fields()
        with patch("catalogue.cart_services.pricing_instant", return_value=hold.expires_at):
            self.assertContains(self.page(), "Hold time has ended")
        self.assertEqual(self.balance(), (3, 1, 2))
        with patch("catalogue.reservation_services.reservation_now", return_value=hold.expires_at):
            self.assertEqual(self.command(fields).status_code, 302)
        hold.refresh_from_db()
        self.assertEqual(hold.state, "expired")
        self.assertEqual(self.balance(), (3, 0, 3))

    def test_cart_and_quote_mutation_blocked_while_held(self):
        self.reserve()
        line = ShopCartLine.objects.get()
        self.assertEqual(self.change("set", reference=str(line.reference), quantity="2").status_code, 409)
        self.assertEqual(self.change("remove", reference=str(line.reference)).status_code, 409)
        self.assertEqual(self.change("delivery", pin="654321").status_code, 409)
        self.assertEqual(self.add().status_code, 409)
        self.assertEqual(self.submit().status_code, 409)
        self.assertEqual(ShopCartLine.objects.get().quantity, 1)
        self.assertEqual(ShopQuote.objects.count(), 1)
        self.assertEqual(self.balance(), (3, 1, 2))

    def test_stock_adjustments_cannot_break_commitments(self):
        self.ready(qty="2")
        self.confirmed()
        self.command(self.reserve_fields())
        variant = Variant.objects.get(pk=self.first)
        before = StockLedger.objects.count()
        with self.assertRaises(CatalogueConflict):
            post(self.owner, self.first, -2, revision=variant.stock_revision)
        self.assertEqual(StockLedger.objects.count(), before)
        self.assertEqual(self.balance(), (3, 2, 1))
        post(self.owner, self.first, -1, revision=variant.stock_revision)
        self.assertEqual(self.balance(), (2, 2, 0))
        self.command(self.release_fields())
        self.assertEqual(self.balance(), (2, 0, 2))

    def test_public_detail_cards_and_pin_check_use_unheld_availability(self):
        self.ready(qty="3")
        self.confirmed()
        self.command(self.reserve_fields())
        stranger = Client()
        page = stranger.get(storefront("product", "cart-chair"), {"sku": "CART-CHAIR"})
        self.assertContains(page, "Out of stock")
        self.assertNotContains(page, "Add to cart")
        self.assertFalse(product_cards().get(pk=self.chair).card_in_stock)
        self.assertEqual(stranger.post(storefront("check-delivery", "cart-chair"), {"sku":"CART-CHAIR","pin":"012345"}).status_code, 409)
        self.assertEqual(self.add(client=stranger).status_code, 409)
        self.assertEqual(stranger.post(storefront("add-cart-intent", "cart-chair"), {"sku":"CART-CHAIR"}).status_code, 409)
        self.client.force_login(self.owner.user)
        stock = self.client.get(reverse("merchant-stock-history", args=[self.first]))
        self.assertContains(stock, "Reserved: 3")
        self.assertContains(stock, "Available: 0")
        self.assertContains(stock, "Reservation commitment history")

    def test_foreign_session_and_csrf_cannot_release(self):
        self.reserve()
        release = self.release_fields()
        stranger = Client()
        self.assertEqual(self.command(release, stranger).status_code, 400)
        self.assertEqual(self.add(client=stranger).status_code, 302)
        self.assertEqual(self.command(release, stranger).status_code, 409)
        self.assertEqual(Client(enforce_csrf_checks=True).post(storefront("cart-reservation"), release).status_code, 403)
        self.assertEqual(stranger.get(storefront("cart-reservation")).status_code, 405)
        self.assertEqual(ShopReservation.objects.get().state, "active")

    def test_stale_quote_delivery_and_stock_deny_hold(self):
        rule = self.ready()
        self.confirmed()
        form = self.reserve_fields()
        save_delivery_rule(self.owner.user, rule_id=rule.rule_id, operation_id=uuid.uuid4(),
                           expected_revision=1, decision="deny", fee=None, eta_days=None,
                           reason="Synthetic delivery withdrawal")
        self.assertEqual(self.command(form).status_code, 409)
        self.assertEqual(ShopReservation.objects.count(), 0)
        self.assertEqual(self.balance(), (3, 0, 3))

    def test_unpublished_reserved_item_can_be_released_without_disclosure(self):
        hold = self.reserve()
        release = self.release_fields()
        publish(self.owner, self.chair, action="product.withdraw")
        page = self.page()
        self.assertContains(page, "Unavailable item")
        self.assertNotContains(page, "CART-CHAIR")
        self.assertEqual(self.command(release).status_code, 302)
        hold.refresh_from_db()
        self.assertEqual(hold.state, "released")
        self.assertEqual(self.balance(), (3, 0, 3))

    def test_database_rejects_negative_availability_and_duplicate_movement(self):
        hold = self.reserve()
        for update in ({"reserved": 4}, {"reserved": -1}, {"on_hand": 0}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Variant.objects.filter(pk=self.first).update(**update)
        line = ShopReservationLine.objects.get(reservation=hold)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ReservationMovement.objects.create(line=line, revision=1, delta=1, reserved_before=1,
                                               reserved_after=2, recorded_at=hold.created_at)
        self.assertEqual(self.balance(), (3, 1, 2))


class ReservationConcurrencyTests(ReservationFixture, TransactionTestCase):
    def setUp(self):
        cart_fixtures.PublicCartTests.setUpTestData.__func__(self)

    def test_gc_03_01_policy_two_independent_buyers_one_unit_and_expiry_replay(self):
        # Prepare two valid confirmed quotes for the same last physical unit,
        # before either starts the reserve command.
        variant = Variant.objects.get(pk=self.first)
        post(self.owner, self.first, -2, revision=variant.stock_revision)
        # Exact store deny overridden only by the explicitly allowed variant.
        self.rule(decision="deny", fee=None, eta_days=None)
        self.rule(scope="variant", target_reference="CART-CHAIR", fee=Decimal("0.00"))
        allowed = self.client.post(storefront("check-delivery", "cart-chair"),
                                   {"sku":"CART-CHAIR", "pin":"012345"})
        denied = self.client.post(storefront("check-delivery", "cart-table"),
                                  {"sku":"CART-TABLE", "pin":"012345"})
        missing = self.client.post(storefront("check-delivery", "cart-chair"),
                                   {"sku":"CART-CHAIR", "pin":"654321"})
        self.assertTrue(allowed.context["delivery_feedback"]["eligible"])
        self.assertFalse(denied.context["delivery_feedback"]["eligible"])
        self.assertFalse(missing.context["delivery_feedback"]["eligible"])
        self.two_items()
        self.assertEqual(self.change("delivery", pin="012345").status_code, 302)
        self.assertFalse(self.page().context["delivery_ok"])
        self.assertEqual(self.submit().status_code, 409)
        self.assertEqual(self.change("delivery", pin="012345", method="pickup").status_code, 400)
        line = ShopCartLine.objects.get(variant_id=self.second)
        self.assertEqual(self.change("remove", reference=str(line.reference)).status_code, 302)
        self.assertTrue(self.page().context["delivery_ok"])
        first_quote = self.confirmed()
        second_client = Client()
        self.assertEqual(self.add(client=second_client).status_code, 302)
        self.assertEqual(self.change("delivery", client=second_client, pin="012345").status_code, 302)
        self.assertEqual(self.submit(client=second_client).status_code, 302)
        self.assertEqual(self.submit("confirm", client=second_client).status_code, 302)
        second_quote = ShopQuote.objects.latest("pk")
        inputs = [(session_binding(self.client.session), first_quote.reference, first_quote.version),
                  (session_binding(second_client.session), second_quote.reference, second_quote.version)]
        before = self.stock()
        barrier = Barrier(2, timeout=15)

        def worker(data):
            close_old_connections()
            try:
                with connections["default"].cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pid = cursor.fetchone()[0]
                binding, reference, version = data
                barrier.wait()
                try:
                    receipt = reservation_command(binding, action="reserve", operation_id=uuid.uuid4(),
                                                  reference=reference, version=version)
                    return (pid, "held", receipt.reservation_id)
                except CatalogueConflict:
                    return (pid, "conflict", None)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(worker, inputs))
        self.assertEqual(len({row[0] for row in outcomes}), 2)
        self.assertCountEqual([row[1] for row in outcomes], ["held", "conflict"])
        hold = ShopReservation.objects.get()
        self.assertEqual((hold.state, hold.revision), ("active", 1))
        self.assertEqual(self.balance(), (1, 1, 0))
        self.assertEqual(ReservationMovement.objects.count(), 1)
        self.assertEqual(self.stock(), before)
        with patch("catalogue.reservation_services.reservation_now", return_value=hold.expires_at):
            expire_reservation(hold.reference, expected_revision=1)
            expire_reservation(hold.reference, expected_revision=1)
        self.assertEqual(self.balance(), (1, 0, 1))
        self.assertEqual(ReservationMovement.objects.count(), 2)
        self.assertEqual(self.stock(), before)
