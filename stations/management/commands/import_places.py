import csv
import gzip
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from stations.models import Place
from stations.place_names import search_keys_for_census_name

DEFAULT_PATH = Path(settings.BASE_DIR) / "data" / "us_places.csv.gz"


class Command(BaseCommand):
    help = "Load US places (Census Gazetteer) used for offline geocoding. Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("--path", type=Path, default=DEFAULT_PATH)

    def handle(self, *args, path: Path, **options):
        places: dict[tuple[str, str], Place] = {}
        with gzip.open(path, "rt", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                for key in search_keys_for_census_name(row["name"]):
                    # First one wins: the file lists cities before townships.
                    places.setdefault(
                        (row["state"], key),
                        Place(
                            state=row["state"],
                            name=row["name"],
                            search_key=key,
                            lat=float(row["lat"]),
                            lng=float(row["lng"]),
                        ),
                    )

        with transaction.atomic():
            Place.objects.all().delete()
            Place.objects.bulk_create(places.values(), batch_size=5000)

        self.stdout.write(self.style.SUCCESS(f"Imported {len(places)} places."))
