import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from preview.models import SyntheticListing


class Command(BaseCommand):
    help = "Load the fixed P00 synthetic catalogue idempotently."

    @transaction.atomic
    def handle(self, *args, **options):
        fixture = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic_catalogue.json"
        rows = json.loads(fixture.read_text(encoding="utf-8"))
        for row in rows:
            sku = row["sku"]
            defaults = {key: value for key, value in row.items() if key != "sku"}
            SyntheticListing.objects.update_or_create(sku=sku, defaults=defaults)
        self.stdout.write(self.style.SUCCESS(f"{len(rows)} synthetic listing keys reconciled."))
