"""Turn a ``TripPlan`` into the JSON returned by the API."""

from django.conf import settings

from .services.geo import Location
from .services.trip_planner import TripPlan


def _assumptions() -> list[str]:
    return [
        f"The truck starts nearly empty, with just enough fuel to reach a station within "
        f"{settings.FIRST_STOP_MAX_MILES:.0f} miles; every other gallon is bought along the route.",
        f"Each extra stop must save more than ${settings.STOP_PENALTY_USD:.0f} in fuel to be worth it.",
        f"Stations within {settings.ROUTE_CORRIDOR_MILES:.0f} miles of the road count as on the route. They "
        "are located at the centre of their city, so 'miles_off_route' is approximate.",
        "Only US stations from the provided price list are considered.",
    ]


def serialize_trip(plan: TripPlan) -> dict:
    fuel_stops = [_serialize_stop(number, stop, plan) for number, stop in enumerate(plan.fuel_plan.stops, 1)]
    return {
        "start": _serialize_location(plan.start),
        "finish": _serialize_location(plan.finish),
        "route": {
            "distance_miles": round(plan.distance_miles, 1),
            "duration_hours": round(plan.duration_seconds / 3600, 1),
        },
        "fuel_summary": {
            "total_cost_usd": round(plan.fuel_plan.total_cost, 2),
            "total_gallons": round(plan.fuel_plan.total_gallons, 1),
            "number_of_stops": len(fuel_stops),
            "vehicle_range_miles": settings.VEHICLE_RANGE_MILES,
            "vehicle_mpg": settings.VEHICLE_MPG,
        },
        "fuel_stops": fuel_stops,
        "map": _map_geojson(plan, fuel_stops),
        "assumptions": _assumptions(),
    }


def _serialize_location(location: Location) -> dict:
    return {"label": location.label, "lat": round(location.lat, 5), "lng": round(location.lng, 5)}


def _serialize_stop(number: int, stop, plan: TripPlan) -> dict:
    station = plan.stations_by_id[stop.station.station_id]
    return {
        "stop_number": number,
        "opis_id": station.opis_id,
        "name": station.name,
        "address": station.address,
        "city": station.city,
        "state": station.state,
        "lat": round(station.lat, 5),
        "lng": round(station.lng, 5),
        "mile_marker": round(stop.station.mile, 1),
        "miles_off_route": round(stop.station.miles_off_route, 1),
        "price_per_gallon": float(station.retail_price),
        "gallons": round(stop.gallons, 2),
        "cost_usd": round(stop.cost, 2),
    }


def _map_geojson(plan: TripPlan, fuel_stops: list[dict]) -> dict:
    """A GeoJSON FeatureCollection: paste it into geojson.io, or see it at ?format=html."""

    def point(lat: float, lng: float, properties: dict) -> dict:
        return {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lng, 5), round(lat, 5)]},
            "properties": properties,
        }

    route = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": plan.route_line.as_lng_lat_pairs()},
        "properties": {"kind": "route", "distance_miles": round(plan.distance_miles, 1)},
    }
    start = point(plan.start.lat, plan.start.lng, {"kind": "start", "label": plan.start.label})
    finish = point(plan.finish.lat, plan.finish.lng, {"kind": "finish", "label": plan.finish.label})
    stops = [point(stop["lat"], stop["lng"], {"kind": "fuel_stop", **stop}) for stop in fuel_stops]

    return {"type": "FeatureCollection", "features": [route, start, finish, *stops]}
