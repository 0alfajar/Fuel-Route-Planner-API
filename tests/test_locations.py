import pytest

from stations.models import Place
from stations.place_names import search_key, search_keys_for_census_name
from trips.services.locations import LocationError, resolve_location


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("St. Louis city", "stlouis"),
        ("Saint Louis", "stlouis"),
        ("Fort Worth city", "ftworth"),
        ("Mt. Vernon", "mtvernon"),
        ("Big Cabin town", "bigcabin"),
        ("Nashville-Davidson metropolitan government (balance)", "nashvilledavidson"),
    ],
)
def test_search_key_normalises_place_names(name, expected):
    assert search_key(name) == expected


def test_hyphenated_census_names_get_a_short_alias():
    assert search_keys_for_census_name("Macon-Bibb County") == ["maconbibbcounty", "macon"]


@pytest.fixture
def chicago(db):
    return Place.objects.create(state="IL", name="Chicago city", search_key="chicago", lat=41.84, lng=-87.68)


def test_resolves_city_and_state(chicago):
    location = resolve_location("  chicago ,  il ")

    assert (location.lat, location.lng) == (chicago.lat, chicago.lng)
    assert location.label == "Chicago, IL"


def test_resolves_coordinates(db):
    location = resolve_location("39.7392, -104.9903")

    assert (location.lat, location.lng) == (39.7392, -104.9903)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("Springfield", "not a valid location"),
        ("IL", "only a state. Add a city"),
        ("Atlantis, ZZ", "Could not find the city"),
        ("51.5072,-0.1276", "outside the contiguous United States"),  # London
    ],
)
def test_rejects_unsupported_locations(db, text, message):
    with pytest.raises(LocationError, match=message):
        resolve_location(text)
