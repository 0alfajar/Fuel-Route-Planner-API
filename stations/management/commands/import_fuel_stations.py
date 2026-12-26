import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from stations.models import FuelStation, Place
from stations.place_names import search_key

DEFAULT_PATH = Path(settings.BASE_DIR) / "data" / "fuel_prices.csv"


class Command(BaseCommand):
    help = "Load the fuel price CSV and geocode each station to its city. Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("--path", type=Path, default=DEFAULT_PATH)

    def handle(self, *args, path: Path, **options):
        coordinates = {
            (state, key): (lat, lng)
            for state, key, lat, lng in Place.objects.values_list("state", "search_key", "lat", "lng")
        }
        if not coordinates:
            raise CommandError("No places loaded. Run `python manage.py import_places` first.")
        us_states = {state for state, _ in coordinates}

        stations: dict[int, FuelStation] = {}
        skipped = Counter()
        with path.open(encoding="utf-8-sig", newline="") as file:
            for raw_row in csv.DictReader(file):
                row = {key: value.strip() for key, value in raw_row.items()}
                if row["State"] not in us_states:
                    skipped["outside the USA"] += 1
                    continue
                location = coordinates.get((row["State"], search_key(row["City"])))
                if location is None:
                    skipped["city not found"] += 1
                    continue

                station = FuelStation(
                    opis_id=int(row["OPIS Truckstop ID"]),
                    name=row["Truckstop Name"],
                    address=row["Address"],
                    city=row["City"],
                    state=row["State"],
                    rack_id=int(row["Rack ID"]),
                    retail_price=Decimal(row["Retail Price"]).quantize(Decimal("0.0001")),
                    lat=location[0],
                    lng=location[1],
                )
                # The CSV lists some stations more than once; keep the cheapest price.
                existing = stations.get(station.opis_id)
                if existing is None or station.retail_price < existing.retail_price:
                    stations[station.opis_id] = station

        with transaction.atomic():
            FuelStation.objects.all().delete()
            FuelStation.objects.bulk_create(stations.values(), batch_size=2000)

        self.stdout.write(self.style.SUCCESS(f"Imported {len(stations)} fuel stations."))
        for reason, count in skipped.items():
            self.stdout.write(f"  skipped {count} rows: {reason}")
