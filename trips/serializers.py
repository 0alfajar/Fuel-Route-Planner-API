from rest_framework import serializers

from .services.geo import Location
from .services.locations import LocationError, resolve_location

LOCATION_HELP = "'City, ST' (e.g. 'Dallas, TX') or 'lat,lng' (e.g. '32.7767,-96.7970')"


class TripQuerySerializer(serializers.Serializer):
    """Validates the query string and turns both locations into coordinates."""

    start = serializers.CharField(max_length=100, help_text=LOCATION_HELP)
    finish = serializers.CharField(max_length=100, help_text=LOCATION_HELP)

    def validate_start(self, value: str) -> Location:
        return _resolve(value)

    def validate_finish(self, value: str) -> Location:
        return _resolve(value)

    def validate(self, attrs):
        start, finish = attrs["start"], attrs["finish"]
        if (start.lat, start.lng) == (finish.lat, finish.lng):
            raise serializers.ValidationError("Start and finish must be different places.")
        return attrs


def _resolve(text: str) -> Location:
    try:
        return resolve_location(text)
    except LocationError as error:
        raise serializers.ValidationError(str(error)) from error
