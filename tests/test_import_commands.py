import gzip
from decimal import Decimal

from django.core.management import call_command

from stations.models import FuelStation, Place

PLACES_CSV = """state,name,lat,lng
TX,Amarillo city,35.2,-101.8
TX,Amarillo CDP,1.0,1.0
OK,Big Cabin town,36.5,-95.2
"""

FUEL_CSV = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
7,WOODSHED OF BIG CABIN,"I-44, EXIT 283",Big Cabin,OK,307,3.00733333
20,PILOT #1,"I-40, EXIT 1",Amarillo,TX,930,3.899
20,PILOT TRAVEL CENTER #1,"I-40, EXIT 1",Amarillo,TX,930,3.799
30,PETRO CALGARY,"HWY 2",Calgary,AB,100,4.10
40,NOWHERE STOP,"I-1",Atlantis,TX,100,3.00
"""


def test_imports_places_and_geocodes_fuel_stations(db, tmp_path):
    places_file = tmp_path / "places.csv.gz"
    with gzip.open(places_file, "wt", encoding="utf-8") as file:
        file.write(PLACES_CSV)
    fuel_file = tmp_path / "fuel.csv"
    fuel_file.write_text(FUEL_CSV, encoding="utf-8")

    call_command("import_places", path=places_file)
    call_command("import_fuel_stations", path=fuel_file)

    # The city (listed first) wins over the CDP with the same name.
    assert Place.objects.get(state="TX", search_key="amarillo").lat == 35.2

    stations = {station.opis_id: station for station in FuelStation.objects.all()}
    assert set(stations) == {7, 20}  # Canada and unknown cities are skipped
    assert stations[20].retail_price == Decimal("3.7990")  # duplicate rows: cheapest wins
    assert (stations[7].lat, stations[7].lng) == (36.5, -95.2)

    # Re-running is safe: it replaces the data instead of duplicating it.
    call_command("import_fuel_stations", path=fuel_file)
    assert FuelStation.objects.count() == 2
