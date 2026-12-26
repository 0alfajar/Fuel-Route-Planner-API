from unittest import mock

import pytest
import requests

from tests.conftest import osrm_response
from trips.services.geo import Location
from trips.services.osrm import RoutingError, decode_polyline, fetch_route

START = Location(lat=35.0, lng=-100.0)
FINISH = Location(lat=35.0, lng=-99.0)


def test_decodes_the_reference_polyline():
    # Example from Google's polyline documentation (precision 5).
    assert decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@", precision=5) == [
        (38.5, -120.2),
        (40.7, -120.95),
        (43.252, -126.453),
    ]


@mock.patch("trips.services.osrm.requests.get")
def test_fetches_a_route_once_and_then_uses_the_cache(get):
    get.return_value = osrm_response([(35.0, -100.0), (35.0, -99.0)], distance_miles=57)

    first = fetch_route(START, FINISH)
    second = fetch_route(START, FINISH)

    assert get.call_count == 1
    assert first == second
    assert first.distance_miles == pytest.approx(57)
    assert first.coordinates == [(35.0, -100.0), (35.0, -99.0)]


@mock.patch("trips.services.osrm.requests.get", side_effect=requests.Timeout)
def test_network_errors_become_routing_errors(get):
    with pytest.raises(RoutingError, match="unavailable"):
        fetch_route(START, FINISH)


@mock.patch("trips.services.osrm.requests.get")
def test_no_route_becomes_a_routing_error(get):
    get.return_value = mock.Mock(**{"json.return_value": {"code": "NoRoute", "routes": []}})

    with pytest.raises(RoutingError, match="NoRoute"):
        fetch_route(START, FINISH)
