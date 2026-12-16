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
        fixture_skus = {row["sku"] for row in rows}
        created = 0
        updated = 0
        unchanged = 0

        for row in rows:
            sku = row["sku"]
            defaults = {key: value for key, value in row.items() if key != "sku"}
            listing, was_created = SyntheticListing.objects.get_or_create(
                sku=sku,
                defaults=defaults,
            )
            if was_created:
                created += 1
                continue

            changed_fields = [
                field for field, value in defaults.items() if getattr(listing, field) != value
            ]
            if changed_fields:
                for field in changed_fields:
                    setattr(listing, field, defaults[field])
                listing.save(update_fields=changed_fields)
                updated += 1
            else:
                unchanged += 1

        deleted, _ = SyntheticListing.objects.exclude(sku__in=fixture_skus).delete()
        total = SyntheticListing.objects.count()
        self.stdout.write(self.style.SUCCESS(
            "synthetic_seed "
            f"created={created} updated={updated} unchanged={unchanged} "
            f"deleted={deleted} total={total}"
        ))
