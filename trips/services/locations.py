"""Turn the user's start/finish text into coordinates, without calling an API.

Accepted formats:
    "Chicago, IL"            a US city and state (looked up in the Census places table)
    "41.8781,-87.6298"       latitude,longitude
"""

import re

from stations.models import Place
from stations.place_names import search_key

from .geo import Location

_COORDINATES = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
_CITY_STATE = re.compile(r"^\s*(?P<city>[^,]+?)\s*,\s*(?P<state>[A-Za-z]{2})\s*$")
_STATE_ONLY = re.compile(r"^\s*[A-Za-z]{2}\s*$")

# The fuel price list only covers the contiguous United States (the "lower 48").
_LOWER_48 = {"min_lat": 24.4, "max_lat": 49.5, "min_lng": -125.0, "max_lng": -66.9}


class LocationError(ValueError):
    """The text could not be turned into a supported location."""


def resolve_location(text: str) -> Location:
    if match := _COORDINATES.match(text):
        location = Location(lat=float(match[1]), lng=float(match[2]), label=text.strip())
    elif match := _CITY_STATE.match(text):
        location = _lookup_city(match["city"], match["state"].upper())
    elif _STATE_ONLY.match(text):
        state = text.strip().upper()
        raise LocationError(f"'{state}' is only a state. Add a city: 'City, {state}' (e.g. 'Chicago, IL').")
    else:
        raise LocationError(
            f"'{text}' is not a valid location. Use 'City, ST' (e.g. 'Dallas, TX') "
            "or 'lat,lng' (e.g. '32.7767,-96.7970')."
        )

    if not _in_lower_48(location):
        raise LocationError(f"'{text}' is outside the contiguous United States.")
    return location


def _lookup_city(city: str, state: str) -> Location:
    place = Place.objects.filter(state=state, search_key=search_key(city)).first()
    if place is None:
        raise LocationError(f"Could not find the city '{city}, {state}'.")
    return Location(lat=place.lat, lng=place.lng, label=f"{city.title()}, {state}")


def _in_lower_48(location: Location) -> bool:
    return (
        _LOWER_48["min_lat"] <= location.lat <= _LOWER_48["max_lat"]
        and _LOWER_48["min_lng"] <= location.lng <= _LOWER_48["max_lng"]
    )
