import numpy as np
import pytest

from trips.services.geo import haversine_miles, to_xyz
from trips.services.osrm import Route
from trips.services.route_stations import StationIndex, find_stations_along_route, resample_route

# A straight east-west road along latitude 35, about 57 miles per degree of longitude.
ROAD_MILES = float(haversine_miles(35.0, -100.0, 35.0, -98.0))
ROAD = Route(distance_miles=ROAD_MILES, duration_seconds=0, coordinates=[(35.0, -100.0), (35.0, -98.0)])


def make_index(stations: list[tuple[int, float, float, float]]) -> StationIndex:
    """stations: (id, price, lat, lng)"""
    ids, prices, lats, lngs = map(np.array, zip(*stations, strict=True))
    return StationIndex(ids=ids, prices=prices.astype(float), xyz=to_xyz(lats, lngs))


def test_resample_places_a_point_every_mile():
    line = resample_route(ROAD)

    assert line.miles[0] == 0
    assert line.miles[-1] == pytest.approx(ROAD_MILES)
    assert np.allclose(np.diff(line.miles[:-1]), 1.0)


def test_finds_stations_near_the_road_with_their_mile_marker():
    line = resample_route(ROAD)
    index = make_index(
        [
            (1, 3.0, 35.02, -99.0),  # ~1.4 miles north of the road, halfway
            (2, 3.0, 36.0, -99.0),  # ~69 miles away: not on the route
            (3, 3.1, 35.0, -100.0),  # at the start
        ]
    )

    stations = find_stations_along_route(line, index, corridor_miles=10)

    assert [s.station_id for s in stations] == [3, 1]
    assert stations[1].mile == pytest.approx(ROAD_MILES / 2, abs=1)
    assert stations[1].miles_off_route == pytest.approx(1.4, abs=0.2)


def test_keeps_only_the_cheapest_station_at_the_same_spot():
    line = resample_route(ROAD)
    index = make_index([(1, 3.5, 35.0, -99.0), (2, 3.2, 35.0, -99.0)])

    stations = find_stations_along_route(line, index, corridor_miles=10)

    assert [s.station_id for s in stations] == [2]
