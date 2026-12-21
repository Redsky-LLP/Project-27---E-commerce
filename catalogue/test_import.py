import csv
import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import MerchantPermission, MerchantRole, MerchantStore
from accounts.services import change_staff_grant

from .import_services import HEADER, MAX_CSV_BYTES, commit_import, preview_import
from .import_views import _spreadsheet_safe
from .models import CatalogueChange, ImportBatch, ImportBatchState, ImportRow, ImportRowState, Product, StockLedger, Variant
from .services import CatalogueConflict, CatalogueInvalid
from .test_publication import run
from .tests import member_with_grants

VIEW = MerchantPermission.CATALOGUE_VIEW
EDIT = MerchantPermission.CATALOGUE_EDIT
IMPORT = MerchantPermission.CATALOGUE_IMPORT
PRICE = MerchantPermission.CATALOGUE_PRICE
CATEGORY = MerchantPermission.CATEGORY_MANAGE
STOCK_VIEW = MerchantPermission.STOCK_VIEW
STOCK_ADJUST = MerchantPermission.STOCK_ADJUST


def csv_bytes(*rows):
    data = io.StringIO(newline="")
    writer = csv.writer(data, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)
    return data.getvalue().encode("utf-8")


def row(sku, *, product="synthetic-chair", label="Synthetic variant", attributes="{}",
        price="", sale="", quantity="0"):
    return [product, sku, label, attributes, price, sale, quantity]


def create_products(owner):
    category = run(owner, "category.create", name="Synthetic items", slug="synthetic-items", parent="").target_id
    run(owner, "attribute.create", code="finish", label="Finish", kind="text")
    run(owner, "attribute.create", code="size", label="Size", kind="text")
    products = []
    for name, slug in (("Synthetic chair", "synthetic-chair"), ("Synthetic shirt", "synthetic-shirt")):
        products.append(run(
            owner, "product.create", title=name, slug=slug, description="Synthetic catalogue import",
            category=category, collections=[], attributes="{}",
        ).target_id)
    return products


def commit(member, batch, key=None, **overrides):
    params = {
        "operation_id": key or uuid.uuid4(), "expected_revision": batch.revision,
        "fingerprint": batch.fingerprint, "confirm": True, **overrides,
    }
    return commit_import(member.user, batch.pk, **params)


class ImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.store = MerchantStore.objects.create(pk=1, name="Synthetic import store")
        cls.owner = member_with_grants(
            cls.store, "synthetic-owner", MerchantRole.OWNER, (VIEW, EDIT, IMPORT, PRICE, CATEGORY),
        )
        cls.importer = member_with_grants(cls.store, "synthetic-importer", permissions=(VIEW, EDIT, IMPORT, PRICE, STOCK_VIEW, STOCK_ADJUST))
        cls.previewer = member_with_grants(cls.store, "synthetic-previewer", permissions=(VIEW, IMPORT))
        cls.no_price = member_with_grants(cls.store, "synthetic-no-price", permissions=(VIEW, EDIT, IMPORT))
        cls.viewer = member_with_grants(cls.store, "synthetic-viewer", permissions=(VIEW,))
        cls.chair, cls.shirt = create_products(cls.owner)

    def _preview(self, *rows, member=None, key=None):
        return preview_import((member or self.importer).user, key or uuid.uuid4(), csv_bytes(*rows))

    def test_preview_mixed_rows_preserves_independent_errors_without_mutation(self):
        run(self.owner, "variant.create", product=self.chair, sku="EXISTING", label="Existing", attributes="{}")
        before = (
            Variant.objects.count(), CatalogueChange.objects.count(),
            tuple(Product.objects.order_by("pk").values_list("revision", flat=True)),
        )
        raw = csv_bytes(
            row(" new-chair ", attributes='{"finish":"Walnut"}', price="2400.00"),
            row("DUP", price="20.00"),
            row(" dup ", price="-10", quantity="-2"),
            row("BAD", attributes='{"unknown":true}', price="-5", quantity="-1"),
            row("existing"),
            ["synthetic-chair", "SHORT"],
            row("NEW-SHIRT", product="synthetic-shirt", attributes='{"size":"M"}'),
        ) + b'"unterminated,broken\n'
        batch = preview_import(self.importer.user, uuid.uuid4(), raw)
        records = list(batch.rows.order_by("row_number"))
        self.assertEqual(batch.state, ImportBatchState.VALIDATED)
        self.assertEqual([r.sku for r in records if r.preview_eligible], ["NEW-CHAIR", "NEW-SHIRT"])
        self.assertIn("Duplicate normalized SKU", " ".join(records[1].errors))
        self.assertIn("Duplicate normalized SKU", " ".join(records[2].errors))
        self.assertIn("regular_price:", " ".join(records[2].errors))
        self.assertIn("stock_quantity:", " ".join(records[2].errors))
        self.assertIn("attributes:", " ".join(records[3].errors))
        self.assertIn("regular_price:", " ".join(records[3].errors))
        self.assertIn("stock_quantity:", " ".join(records[3].errors))
        self.assertIn("SKU already exists", " ".join(records[4].errors))
        self.assertIn("seven columns", " ".join(records[5].errors))
        self.assertIn("Malformed CSV quoting", " ".join(records[7].errors))
        self.assertEqual(records[2].payload, {})
        self.assertEqual(
            (Variant.objects.count(), CatalogueChange.objects.count(),
             tuple(Product.objects.order_by("pk").values_list("revision", flat=True))),
            before,
        )

    def test_commit_valid_rows_prices_preserve_rejections_and_exact_retry(self):
        raw = csv_bytes(
            row("CHAIR-A", price="2400.00", sale="2000.00", attributes='{"finish":"Natural"}'),
            row("CHAIR-B", price="2600.00", attributes='{"finish":"Walnut"}'),
            row("DUP"), row("dup"), row("INVALID", quantity="-1"),
        )
        batch = preview_import(self.importer.user, uuid.uuid4(), raw)
        before_revision = Product.objects.get(pk=self.chair).revision
        self.assertEqual(Variant.objects.count(), 0)
        operation = uuid.uuid4()
        result = commit(self.importer, batch, operation)
        retry = commit(self.importer, batch, operation)
        self.assertEqual((result.pk, retry.pk, retry.revision), (batch.pk, batch.pk, 2))
        self.assertEqual(result.state, ImportBatchState.COMMITTED)
        self.assertEqual(result.rows.filter(state=ImportRowState.COMMITTED).count(), 2)
        self.assertEqual(result.rows.filter(state=ImportRowState.REJECTED).count(), 3)
        self.assertEqual(Variant.objects.count(), 2)
        self.assertEqual(Variant.objects.get(sku="CHAIR-A").regular_price, Decimal("2400.00"))
        self.assertEqual(Variant.objects.get(sku="CHAIR-A").sale_price, Decimal("2000.00"))
        self.assertEqual(Product.objects.get(pk=self.chair).revision, before_revision + 4)
        self.assertEqual(CatalogueChange.objects.filter(action="variant.create").count(), 2)
        self.assertEqual(CatalogueChange.objects.filter(action="variant.price").count(), 2)
        self.assertEqual(result.rows.get(sku="CHAIR-A").variant_id, Variant.objects.get(sku="CHAIR-A").pk)
        second = preview_import(self.importer.user, uuid.uuid4(), raw)
        self.assertEqual(second.state, ImportBatchState.REJECTED)
        self.assertEqual(second.rows.filter(state=ImportRowState.READY).count(), 0)
        self.assertEqual(Variant.objects.count(), 2)

    def test_positive_opening_quantity_commits_through_ledger(self):
        batch = self._preview(row("WITH-STOCK", quantity="12"), row("ZERO-STOCK", quantity="0"))
        opening = batch.rows.get(sku="WITH-STOCK")
        self.assertEqual(opening.requested_quantity, 12)
        self.assertEqual(batch.rows.filter(preview_eligible=True).count(), 2)
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(StockLedger.objects.count(), 0)
        key = uuid.uuid4()
        result = commit(self.importer, batch, key)
        self.assertEqual(result.state, ImportBatchState.COMMITTED)
        self.assertEqual(commit(self.importer, batch, key).pk, batch.pk)
        positive = Variant.objects.get(sku="WITH-STOCK")
        zero = Variant.objects.get(sku="ZERO-STOCK")
        self.assertEqual((positive.on_hand, positive.stock_revision), (12, 1))
        self.assertEqual((zero.on_hand, zero.stock_revision), (0, 0))
        opening.refresh_from_db()
        self.assertEqual((opening.variant_id, opening.committed_quantity), (positive.pk, 12))
        event = StockLedger.objects.get()
        self.assertEqual((event.import_row_id, event.variant_id, event.delta), (opening.pk, positive.pk, 12))
        self.assertEqual((event.quantity_before, event.quantity_after), (0, 12))
        self.assertEqual(event.kind, "import_opening")
        self.assertEqual(event.actor_id, self.importer.pk)

    def test_positive_opening_without_stock_grants_is_denied_without_partial_commit(self):
        batch = self._preview(row("WITH-STOCK", quantity="12"), row("ZERO-STOCK"), member=self.no_price)
        before = CatalogueChange.objects.count()
        with self.assertRaises(PermissionDenied):
            commit(self.no_price, batch)
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(StockLedger.objects.count(), 0)
        self.assertEqual(CatalogueChange.objects.count(), before)
        batch.refresh_from_db()
        self.assertIsNone(batch.commit_key)
        self.assertEqual(batch.rows.filter(state=ImportRowState.READY).count(), 2)

    def test_gc_01_01_mixed_file_replay_and_stock_revocation(self):
        raw = (Path(__file__).parent / "fixtures" / "p01_mixed_variants.csv").read_bytes()
        batch = preview_import(self.importer.user, uuid.uuid4(), raw)
        self.assertEqual(batch.rows.count(), 7)
        self.assertEqual(batch.rows.filter(preview_eligible=True).count(), 2)
        self.assertEqual(sum(r.requested_quantity for r in batch.rows.filter(preview_eligible=True)), 15)
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(StockLedger.objects.count(), 0)
        self.client.force_login(self.importer.user)
        detail = reverse("merchant-import-detail", args=[batch.pk])
        url = reverse("merchant-import-commit", args=[batch.pk])
        self.assertContains(self.client.get(detail), "Eligible staged opening quantity: 15")
        self.assertContains(self.client.get(detail), "Commit eligible rows")
        key = uuid.uuid4()
        confirmation = {
            "operation_id": str(key), "expected_revision": 1,
            "fingerprint": batch.fingerprint, "confirm": "on",
        }
        change_staff_grant(
            self.owner.user, target_id=self.importer.pk, permission=STOCK_ADJUST,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertNotContains(self.client.get(detail), "Commit eligible rows")
        self.assertEqual(self.client.post(url, confirmation).status_code, 403)
        self.assertEqual((Variant.objects.count(), StockLedger.objects.count()), (0, 0))
        change_staff_grant(
            self.owner.user, target_id=self.importer.pk, permission=STOCK_ADJUST,
            enabled=True, expected_revision=1, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.post(url, confirmation).status_code, 302)
        self.assertEqual(self.client.post(url, confirmation).status_code, 302)
        self.assertCountEqual(Variant.objects.values_list("on_hand", flat=True), [5, 10])
        self.assertEqual(sum(StockLedger.objects.values_list("delta", flat=True)), 15)
        self.assertEqual(StockLedger.objects.count(), 2)
        self.assertEqual(batch.rows.filter(state=ImportRowState.COMMITTED).count(), 2)
        self.assertEqual(batch.rows.filter(state=ImportRowState.REJECTED).count(), 5)
        self.assertEqual(sum(batch.rows.values_list("committed_quantity", flat=True)), 15)
        self.assertContains(self.client.get(detail), "Committed opening quantity: 15")
        retry = preview_import(self.importer.user, uuid.uuid4(), raw)
        self.assertEqual(retry.state, ImportBatchState.REJECTED)
        change_staff_grant(
            self.owner.user, target_id=self.importer.pk, permission=STOCK_ADJUST,
            enabled=False, expected_revision=2, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.post(url, confirmation).status_code, 403)
        self.assertCountEqual(Variant.objects.values_list("on_hand", flat=True), [5, 10])
        self.assertEqual(StockLedger.objects.count(), 2)

    def test_preview_key_replay_and_conflict(self):
        key = uuid.uuid4()
        first = self._preview(row("A"), key=key)
        retry = self._preview(row("A"), key=key)
        self.assertEqual(first.pk, retry.pk)
        with self.assertRaises(CatalogueConflict):
            self._preview(row("B"), key=key)
        self.assertEqual(ImportBatch.objects.count(), 1)
        self.assertEqual(ImportRow.objects.count(), 1)

    def test_commit_checks_fingerprint_revision_and_reused_key(self):
        first = self._preview(row("A"))
        second = self._preview(row("B", product="synthetic-shirt"))
        key = uuid.uuid4()
        for override in ({"fingerprint": "0" * 64}, {"expected_revision": 2}, {"confirm": False}):
            with self.subTest(override=override), self.assertRaises((CatalogueInvalid, CatalogueConflict)):
                commit(self.importer, first, key, **override)
        self.assertEqual(Variant.objects.count(), 0)
        commit(self.importer, first, key)
        with self.assertRaises(CatalogueConflict):
            commit(self.importer, second, key)
        self.assertEqual(Variant.objects.count(), 1)

    def test_stale_product_and_new_duplicate_are_rejected_at_commit(self):
        batch = self._preview(row("CHAIR-C"), row("SHIRT-C", product="synthetic-shirt"))
        current = Product.objects.get(pk=self.chair)
        run(
            self.owner, "product.edit", current.pk, current.revision, title="Changed",
            description=current.description, category=current.category_id, collections=[], attributes="{}",
        )
        run(self.owner, "variant.create", product=self.shirt, sku="SHIRT-C", label="Existing", attributes="{}")
        result = commit(self.importer, batch)
        self.assertEqual(result.state, ImportBatchState.REJECTED)
        self.assertEqual(result.rows.filter(state=ImportRowState.CONFLICT).count(), 2)
        self.assertIn("Product changed since preview", " ".join(result.rows.get(sku="CHAIR-C").errors))
        self.assertIn("SKU now exists", " ".join(result.rows.get(sku="SHIRT-C").errors))
        self.assertEqual(Variant.objects.count(), 1)
        self.assertEqual(Variant.objects.get().label, "Existing")
        self.assertEqual(Product.objects.get(pk=self.chair).title, "Changed")

    def test_one_stale_row_does_not_block_unrelated_ready_row(self):
        batch = self._preview(row("CHAIR-C"), row("SHIRT-C", product="synthetic-shirt"))
        run(self.owner, "variant.create", product=self.chair, sku="CHAIR-C", label="Existing", attributes="{}")
        result = commit(self.importer, batch)
        self.assertEqual(result.state, ImportBatchState.COMMITTED)
        self.assertEqual(result.rows.get(sku="CHAIR-C").state, ImportRowState.CONFLICT)
        self.assertEqual(result.rows.get(sku="SHIRT-C").state, ImportRowState.COMMITTED)
        self.assertEqual(Variant.objects.count(), 2)
        self.assertEqual(Variant.objects.get(sku="CHAIR-C").label, "Existing")

    def test_preview_grants_do_not_authorize_commit_or_price_write(self):
        batch = self._preview(row("A"), member=self.previewer)
        with self.assertRaises(PermissionDenied):
            commit(self.previewer, batch)
        priced = self._preview(row("P", price="15.00"), member=self.no_price)
        with self.assertRaises(PermissionDenied):
            commit(self.no_price, priced)
        with self.assertRaises(PermissionDenied):
            preview_import(self.viewer.user, uuid.uuid4(), csv_bytes(row("B")))
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(ImportBatch.objects.count(), 2)
        self.assertEqual(ImportRow.objects.filter(state=ImportRowState.READY).count(), 2)

    def test_revoked_import_grant_denies_existing_session_commit(self):
        batch = self._preview(row("A", price="2.00"))
        self.client.force_login(self.importer.user)
        url = reverse("merchant-import-commit", args=[batch.pk])
        change_staff_grant(
            self.owner.user, target_id=self.importer.pk, permission=IMPORT,
            enabled=False, expected_revision=0, operation_id=uuid.uuid4(),
        )
        self.assertEqual(self.client.post(url, {
            "operation_id": uuid.uuid4(), "expected_revision": 1,
            "fingerprint": batch.fingerprint, "confirm": "on",
        }).status_code, 403)
        self.assertEqual(Variant.objects.count(), 0)
        self.assertEqual(batch.rows.get().state, ImportRowState.READY)

    def test_file_header_encoding_and_size_are_bounded(self):
        for raw in (
            b"a,b\n1,2\n", b"\xff\xfe\x00", b"x" * (MAX_CSV_BYTES + 1),
            csv_bytes(*[row(f"SKU-{i}") for i in range(501)]),
            csv_bytes(row("X")) + b"\x00",
            csv_bytes(),
        ):
            with self.subTest(length=len(raw)), self.assertRaises(CatalogueInvalid):
                preview_import(self.importer.user, uuid.uuid4(), raw)
        self.assertEqual(ImportBatch.objects.count(), 0)
        self.assertEqual(Variant.objects.count(), 0)

    def test_http_preview_commit_report_csrf_and_batch_isolation(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.importer.user)
        url = reverse("merchant-import")
        page = client.get(url)
        self.assertContains(page, "Preview synthetic variants")
        raw = csv_bytes(row("HTTP-1"), row("HTTP-BAD", quantity="-1"))

        def data(csrf=True):
            data = {
                "operation_id": str(uuid.uuid4()),
                "csv_file": SimpleUploadedFile("synthetic.csv", raw, content_type="text/csv"),
            }
            if csrf:
                data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
            return data

        self.assertEqual(client.post(url, data(False)).status_code, 403)
        self.assertEqual(ImportBatch.objects.count(), 0)
        uploaded = client.post(url, data())
        self.assertEqual(uploaded.status_code, 302)
        batch = ImportBatch.objects.get()
        self.assertContains(client.get(uploaded.url), "Eligible at preview: 1")
        self.assertEqual(Variant.objects.count(), 0)
        report_url = reverse("merchant-import-rows", args=[batch.pk])
        report = client.get(report_url)
        self.assertEqual(report.status_code, 200)
        report_rows = list(csv.reader(io.StringIO(report.content.decode("utf-8"))))
        self.assertEqual(report_rows[1][1:3], ["HTTP-1", "ready"])
        self.assertEqual(report_rows[2][1:3], ["HTTP-BAD", "rejected"])
        commit_url = reverse("merchant-import-commit", args=[batch.pk])
        confirm = {
            "operation_id": str(uuid.uuid4()), "expected_revision": batch.revision,
            "fingerprint": batch.fingerprint, "confirm": "on",
        }
        self.assertEqual(client.post(commit_url, confirm).status_code, 403)
        confirm["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(commit_url, confirm).status_code, 302)
        self.assertEqual(client.post(commit_url, confirm).status_code, 302)
        self.assertEqual(Variant.objects.count(), 1)
        self.client.force_login(self.previewer.user)
        self.assertEqual(self.client.get(uploaded.url).status_code, 404)
        self.assertEqual(self.client.get(report_url).status_code, 404)
        self.client.force_login(self.viewer.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(report_url).status_code, 403)

    def test_row_evidence_spreadsheet_cells_neutralized(self):
        for value in ("=1+1", " +1", "-1", "@SUM(A1)", "\t=1"):
            self.assertTrue(_spreadsheet_safe(value).startswith("'"))
        self.assertEqual(_spreadsheet_safe("SKU-1"), "SKU-1")

    def test_database_requires_committed_row_to_match_requested_opening_quantity(self):
        batch = self._preview(row("A", quantity="2"))
        existing = run(self.owner, "variant.create", product=self.chair, sku="EXISTING", label="Existing", attributes="{}")
        with self.assertRaises(IntegrityError), transaction.atomic():
            batch.rows.update(state=ImportRowState.COMMITTED, variant_id=existing.target_id, committed_quantity=0)
        self.assertEqual(batch.rows.get().state, ImportRowState.READY)


class ImportConcurrencyTests(TransactionTestCase):
    def test_two_actors_competing_for_same_sku_commit_at_most_one_variant(self):
        store = MerchantStore.objects.create(pk=1, name="Synthetic concurrency store")
        owner = member_with_grants(store, "synthetic-owner", MerchantRole.OWNER, (VIEW, EDIT, IMPORT, PRICE, CATEGORY))
        create_products(owner)
        actors = [
            member_with_grants(store, "synthetic-import-a", permissions=(VIEW, EDIT, IMPORT)),
            member_with_grants(store, "synthetic-import-b", permissions=(VIEW, EDIT, IMPORT)),
        ]
        raw = csv_bytes(row("COMPETING"))
        batches = [preview_import(actor.user, uuid.uuid4(), raw) for actor in actors]
        self.assertTrue(all(batch.state == ImportBatchState.VALIDATED for batch in batches))
        barrier = Barrier(2, timeout=10)

        def worker(inputs):
            user_id, batch_id, fingerprint = inputs
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=user_id)
                barrier.wait()
                result = commit_import(
                    user, batch_id, operation_id=uuid.uuid4(), expected_revision=1,
                    fingerprint=fingerprint, confirm=True,
                )
                return result.state
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, [
                (actor.user_id, batch.pk, batch.fingerprint) for actor, batch in zip(actors, batches)
            ]))
        self.assertCountEqual(results, [ImportBatchState.COMMITTED, ImportBatchState.REJECTED])
        self.assertEqual(Variant.objects.filter(sku="COMPETING").count(), 1)
        self.assertEqual(ImportRow.objects.filter(state=ImportRowState.COMMITTED).count(), 1)
        self.assertEqual(ImportRow.objects.filter(state=ImportRowState.CONFLICT).count(), 1)
