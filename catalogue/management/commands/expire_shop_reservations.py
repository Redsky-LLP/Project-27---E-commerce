from django.core.management.base import BaseCommand, CommandError

from catalogue.reservation_services import expire_due_reservations
from catalogue.services import CatalogueConflict, CatalogueInvalid


class Command(BaseCommand):
    help = "Expire due synthetic P03 reservations and release commitments once."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        try:
            count = expire_due_reservations(limit=options["limit"])
        except (CatalogueConflict, CatalogueInvalid) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f"reservations_expired={count}")
