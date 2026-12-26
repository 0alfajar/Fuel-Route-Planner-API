from unittest import mock

import pytest
from django.core.cache import cache

from trips.services.route_stations import get_station_index


@pytest.fixture(autouse=True)
def isolated_cache(settings, tmp_path):
    """Tests use their own cache folder, never the developer's real route cache."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
            "LOCATION": tmp_path / "cache",
        }
    }


@pytest.fixture(autouse=True)
def fresh_caches(isolated_cache):
    """Each test starts without cached routes or a cached station index."""
    cache.clear()
    get_station_index.cache_clear()
    yield
    get_station_index.cache_clear()


def encode_polyline(coordinates: list[tuple[float, float]], precision: int = 6) -> str:
    """Test helper: the inverse of ``osrm.decode_polyline``."""
    factor = 10**precision
    output, previous = [], (0, 0)
    for lat, lng in coordinates:
        current = (round(lat * factor), round(lng * factor))
        for delta in (current[0] - previous[0], current[1] - previous[1]):
            value = ~(delta << 1) if delta < 0 else delta << 1
            while value >= 0x20:
                output.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            output.append(chr(value + 63))
        previous = current
    return "".join(output)


def osrm_response(coordinates: list[tuple[float, float]], distance_miles: float) -> mock.Mock:
    """A fake ``requests`` response shaped like OSRM's /route answer."""
    response = mock.Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": distance_miles * 1609.344,
                "duration": distance_miles / 60 * 3600,
                "geometry": encode_polyline(coordinates),
            }
        ],
    }
    return response
