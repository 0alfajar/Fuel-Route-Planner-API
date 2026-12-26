from decimal import Decimal
from unittest import mock

import pytest
import requests
from django.urls import reverse

from stations.models import FuelStation, Place
from tests.conftest import osrm_response
from trips.services.geo import haversine_miles

URL = reverse("trips:route")

# Fake road: due east from "Westville, TX" to "Eastville, TX" along latitude 33 (~580 miles).
WEST, EAST = (33.0, -102.0), (33.0, -92.0)
ROAD_MILES = float(haversine_miles(*WEST, *EAST))


@pytest.fixture
def trip_data(db):
    Place.objects.create(state="TX", name="Westville city", search_key="westville", lat=WEST[0], lng=WEST[1])
    Place.objects.create(state="TX", name="Eastville city", search_key="eastville", lat=EAST[0], lng=EAST[1])
    for opis_id, lng, price in [(1, -101.9, "3.50"), (2, -97.0, "2.90"), (3, -95.0, "3.90")]:
        FuelStation.objects.create(
            opis_id=opis_id,
            name=f"Station {opis_id}",
            address="I-20",
            city="Somewhere",
            state="TX",
            rack_id=1,
            retail_price=Decimal(price),
            lat=33.0,
            lng=lng,
        )


@pytest.fixture
def osrm():
    with mock.patch("trips.services.osrm.requests.get") as get:
        get.return_value = osrm_response([WEST, EAST], distance_miles=ROAD_MILES)
        yield get


def test_plans_a_trip_with_the_cheapest_fuel_stops(client, trip_data, osrm):
    response = client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX"})

    assert response.status_code == 200
    body = response.json()
    assert body["route"]["distance_miles"] == pytest.approx(ROAD_MILES, abs=0.1)
    # Just enough at the first station to reach the cheap one, then the rest of the trip there.
    assert [stop["opis_id"] for stop in body["fuel_stops"]] == [1, 2]
    assert body["fuel_summary"]["total_gallons"] == pytest.approx((ROAD_MILES - 5.8) / 10, abs=0.2)
    assert body["fuel_summary"]["total_cost_usd"] == pytest.approx(
        sum(stop["cost_usd"] for stop in body["fuel_stops"]), abs=0.01
    )
    kinds = [feature["properties"]["kind"] for feature in body["map"]["features"]]
    assert kinds == ["route", "start", "finish", "fuel_stop", "fuel_stop"]


def test_calls_the_routing_api_once_per_trip(client, trip_data, osrm):
    client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX"})
    client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX"})

    assert osrm.call_count == 1  # the second request is served from the route cache


def test_html_format_renders_the_map(client, trip_data, osrm):
    response = client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX", "format": "html"})

    assert response.status_code == 200
    assert "text/html" in response["Content-Type"]
    assert b'id="trip-map"' in response.content


def test_invalid_location_returns_400(client, trip_data, osrm):
    response = client.get(URL, {"start": "Westville, TX", "finish": "Atlantis, ZZ"})

    assert response.status_code == 400
    assert "Could not find the city" in response.json()["finish"][0]
    osrm.assert_not_called()


def test_missing_parameters_return_400(client, db):
    response = client.get(URL)

    assert response.status_code == 400
    assert set(response.json()) == {"start", "finish"}


def test_route_without_stations_returns_422(client, trip_data, osrm):
    FuelStation.objects.all().delete()

    response = client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX"})

    assert response.status_code == 422
    assert "No fuel station" in response.json()["detail"]


def test_routing_outage_returns_502(client, trip_data):
    with mock.patch("trips.services.osrm.requests.get", side_effect=requests.ConnectionError):
        response = client.get(URL, {"start": "Westville, TX", "finish": "Eastville, TX"})

    assert response.status_code == 502


def test_home_page_shows_the_form(client, db):
    response = client.get(reverse("home"))

    assert response.status_code == 200
    assert b"Plan trip" in response.content
