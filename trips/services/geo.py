"""Small geometry helpers shared by the trip services."""

from dataclasses import dataclass

import numpy as np

EARTH_RADIUS_MILES = 3958.8
METERS_PER_MILE = 1609.344


@dataclass(frozen=True)
class Location:
    lat: float
    lng: float
    label: str = ""


def to_xyz(lat, lng) -> np.ndarray:
    """Project lat/lng (degrees) onto a sphere of Earth's radius, in miles.

    Straight-line distance between these points is practically the road-side
    distance for the short ranges we care about, and it lets us use a KD-tree.
    """
    lat, lng = np.radians(lat), np.radians(lng)
    return EARTH_RADIUS_MILES * np.column_stack(
        [np.cos(lat) * np.cos(lng), np.cos(lat) * np.sin(lng), np.sin(lat)]
    )


def haversine_miles(lat1, lng1, lat2, lng2) -> np.ndarray:
    """Great-circle distance in miles; works on scalars and numpy arrays."""
    lat1, lng1, lat2, lng2 = map(np.radians, (lat1, lng1, lat2, lng2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))
