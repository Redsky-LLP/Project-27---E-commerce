from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.db import DatabaseError
from django.test import Client, TestCase

from .models import SyntheticListing


class BaselineTests(TestCase):
    def test_seed_is_repeatable_and_served_from_database(self):
        first = StringIO()
        second = StringIO()
        call_command("seed_demo", stdout=first)
        call_command("seed_demo", stdout=second)

        self.assertIn("created=4", first.getvalue())
        self.assertIn("total=4", first.getvalue())
        self.assertIn("unchanged=4", second.getvalue())
        self.assertIn("total=4", second.getvalue())
        self.assertEqual(SyntheticListing.objects.count(), 4)
        SyntheticListing.objects.filter(sku="grove-side-table").update(name="Readback sample")
        self.assertContains(self.client.get("/"), "Readback sample")

    def test_seed_restores_fixture_values_and_removes_drift(self):
        call_command("seed_demo", stdout=StringIO())
        SyntheticListing.objects.filter(sku="grove-side-table").update(name="Drift")
        SyntheticListing.objects.create(
            sku="unexpected-row",
            name="Unexpected",
            category="Synthetic drift",
            price_rupees=1,
        )

        output = StringIO()
        call_command("seed_demo", stdout=output)

        self.assertEqual(SyntheticListing.objects.count(), 4)
        self.assertFalse(SyntheticListing.objects.filter(sku="unexpected-row").exists())
        self.assertEqual(
            SyntheticListing.objects.get(sku="grove-side-table").name,
            "Grove Teak Side Table",
        )
        self.assertIn("updated=1", output.getvalue())
        self.assertIn("deleted=1", output.getvalue())

    def test_empty_state(self):
        self.assertContains(self.client.get("/"), "No fixtures loaded.")

    def test_live_and_ready(self):
        self.assertEqual(self.client.get("/health/live/").json(), {"status": "alive"})
        self.assertEqual(self.client.get("/health/ready/").json(), {"status": "ready"})

    def test_readiness_failure_is_redacted(self):
        with patch.object(SyntheticListing.objects, "exists", side_effect=DatabaseError("internal detail")):
            result = self.client.get("/health/ready/")
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.json(), {"status": "unavailable"})

    def test_public_routes_reject_posts(self):
        csrf_enforcing_client = Client(enforce_csrf_checks=True)
        for path in ("/", "/health/live/", "/health/ready/"):
            with self.subTest(path=path):
                self.assertEqual(csrf_enforcing_client.post(path).status_code, 405)
