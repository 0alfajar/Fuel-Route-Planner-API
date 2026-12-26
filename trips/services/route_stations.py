"""Find which fuel stations lie along a route, and how far along it they are.

1. Resample the road geometry to one point per mile ("mile markers").
2. Put those points in a KD-tree and ask, for every station, which mile marker
   is closest and how far away it is.
3. Stations within the corridor are on the route; their mile marker tells the
   fuel planner where they are.

Checking ~7,000 stations against a cross-country route takes a few milliseconds.
"""

from dataclasses import dataclass
from functools import cache

import numpy as np
from scipy.spatial import cKDTree

from stations.models import FuelStation

from .geo import haversine_miles, to_xyz
from .osrm import Route


@dataclass(frozen=True)
class RouteLine:
    """The route as evenly spaced points, each with its distance from the start."""

    lats: np.ndarray
    lngs: np.ndarray
    miles: np.ndarray

    def as_lng_lat_pairs(self) -> list[list[float]]:
        return np.column_stack([self.lngs, self.lats]).round(5).tolist()


@dataclass(frozen=True)
class StationOnRoute:
    station_id: int
    price: float
    mile: float  # how far along the route the station is
    miles_off_route: float


@dataclass(frozen=True)
class StationIndex:
    """All stations as numpy arrays, loaded once per process."""

    ids: np.ndarray
    prices: np.ndarray
    xyz: np.ndarray


@cache
def get_station_index() -> StationIndex:
    rows = list(FuelStation.objects.values_list("id", "retail_price", "lat", "lng"))
    if not rows:
        return StationIndex(ids=np.empty(0, int), prices=np.empty(0), xyz=np.empty((0, 3)))
    ids, prices, lats, lngs = zip(*rows, strict=True)
    return StationIndex(
        ids=np.array(ids),
        prices=np.array(prices, dtype=float),
        xyz=to_xyz(np.array(lats), np.array(lngs)),
    )


def resample_route(route: Route, step_miles: float = 1.0) -> RouteLine:
    coordinates = np.array(route.coordinates)
    lats, lngs = coordinates[:, 0], coordinates[:, 1]

    segment_miles = haversine_miles(lats[:-1], lngs[:-1], lats[1:], lngs[1:])
    cumulative = np.concatenate([[0.0], np.cumsum(segment_miles)])
    # Trust OSRM's road distance; scale our straight-segment sum to match it.
    if cumulative[-1] > 0:
        cumulative *= route.distance_miles / cumulative[-1]

    miles = np.append(np.arange(0.0, cumulative[-1], step_miles), cumulative[-1])
    return RouteLine(
        lats=np.interp(miles, cumulative, lats),
        lngs=np.interp(miles, cumulative, lngs),
        miles=miles,
    )


def find_stations_along_route(
    line: RouteLine, index: StationIndex, corridor_miles: float
) -> list[StationOnRoute]:
    if len(index.ids) == 0:
        return []

    tree = cKDTree(to_xyz(line.lats, line.lngs))
    distances, nearest_point = tree.query(index.xyz, distance_upper_bound=corridor_miles)
    on_route = np.flatnonzero(np.isfinite(distances))

    # Many stations share a mile marker (same city); only the cheapest is worth a stop.
    cheapest_per_mile: dict[float, StationOnRoute] = {}
    for i in on_route:
        station = StationOnRoute(
            station_id=int(index.ids[i]),
            price=float(index.prices[i]),
            mile=float(line.miles[nearest_point[i]]),
            miles_off_route=float(distances[i]),
        )
        current = cheapest_per_mile.get(station.mile)
        if current is None or station.price < current.price:
            cheapest_per_mile[station.mile] = station

    return sorted(cheapest_per_mile.values(), key=lambda station: station.mile)
