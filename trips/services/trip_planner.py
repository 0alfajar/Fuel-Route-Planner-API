"""Plan a trip: route -> stations along it -> cheapest fuel stops.

This is the only place that knows the order of the steps; each step lives in
its own module and can be read (and tested) on its own.
"""

from dataclasses import dataclass

from django.conf import settings

from stations.models import FuelStation

from .fuel_planner import FuelPlan, Vehicle, plan_fuel_stops
from .geo import Location
from .osrm import fetch_route
from .route_stations import RouteLine, find_stations_along_route, get_station_index, resample_route


@dataclass(frozen=True)
class TripPlan:
    start: Location
    finish: Location
    distance_miles: float
    duration_seconds: float
    route_line: RouteLine
    fuel_plan: FuelPlan
    stations_by_id: dict[int, FuelStation]  # full details of the stations we stop at


def plan_trip(start: Location, finish: Location) -> TripPlan:
    route = fetch_route(start, finish)  # the only external API call
    route_line = resample_route(route)
    stations = find_stations_along_route(
        route_line, get_station_index(), corridor_miles=settings.ROUTE_CORRIDOR_MILES
    )
    fuel_plan = plan_fuel_stops(
        stations,
        route_miles=route.distance_miles,
        vehicle=Vehicle(range_miles=settings.VEHICLE_RANGE_MILES, miles_per_gallon=settings.VEHICLE_MPG),
        first_stop_max_miles=settings.FIRST_STOP_MAX_MILES,
        stop_penalty_usd=settings.STOP_PENALTY_USD,
    )
    stop_ids = [stop.station.station_id for stop in fuel_plan.stops]

    return TripPlan(
        start=start,
        finish=finish,
        distance_miles=route.distance_miles,
        duration_seconds=route.duration_seconds,
        route_line=route_line,
        fuel_plan=fuel_plan,
        stations_by_id=FuelStation.objects.in_bulk(stop_ids),
    )
