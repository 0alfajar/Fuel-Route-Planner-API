"""Client for OSRM, a free open-source routing engine (no API key needed).

One trip = one HTTP call. Routes are cached, so asking for the same trip
again does not call OSRM at all.
"""

import logging
import time
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

from .geo import METERS_PER_MILE, Location

logger = logging.getLogger(__name__)


class RoutingError(Exception):
    """OSRM could not produce a route (no road connection, service down, ...)."""


@dataclass(frozen=True)
class Route:
    distance_miles: float
    duration_seconds: float
    coordinates: list[tuple[float, float]]  # (lat, lng) pairs along the road


def fetch_route(start: Location, finish: Location) -> Route:
    cache_key = f"osrm:{start.lat:.5f},{start.lng:.5f}:{finish.lat:.5f},{finish.lng:.5f}"
    if (route := cache.get(cache_key)) is None:
        route = _request_route(start, finish)
        cache.set(cache_key, route)
    return route


def _request_route(start: Location, finish: Location) -> Route:
    # OSRM expects lng,lat order.
    url = f"{settings.OSRM_BASE_URL}/route/v1/driving/{start.lng},{start.lat};{finish.lng},{finish.lat}"
    # Full geometry keeps the line on the actual road; polyline6 is ~5x smaller than GeoJSON.
    params = {"overview": "full", "geometries": "polyline6"}

    started = time.perf_counter()
    try:
        response = requests.get(url, params=params, timeout=settings.OSRM_TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        raise RoutingError("The routing service is unavailable, please try again.") from error
    logger.info("OSRM route fetched in %.2fs", time.perf_counter() - started)

    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RoutingError(f"No drivable route found ({payload.get('code', 'unknown error')}).")

    route = payload["routes"][0]
    return Route(
        distance_miles=route["distance"] / METERS_PER_MILE,
        duration_seconds=route["duration"],
        coordinates=decode_polyline(route["geometry"], precision=6),
    )


def decode_polyline(encoded: str, precision: int = 6) -> list[tuple[float, float]]:
    """Decode a Google-style encoded polyline into (lat, lng) pairs.

    Format: https://developers.google.com/maps/documentation/utilities/polylinealgorithm
    Each value is a delta from the previous one, stored as 5-bit chunks.
    """
    coordinates, index, lat, lng = [], 0, 0, 0
    factor = 10**precision
    while index < len(encoded):
        deltas = []
        for _ in range(2):  # one delta for lat, one for lng
            result, shift = 0, 0
            while True:
                chunk = ord(encoded[index]) - 63
                index += 1
                result |= (chunk & 0x1F) << shift
                shift += 5
                if chunk < 0x20:
                    break
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
        lat += deltas[0]
        lng += deltas[1]
        coordinates.append((lat / factor, lng / factor))
    return coordinates
