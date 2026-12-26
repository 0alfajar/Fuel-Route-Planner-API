from django.db import models


class Place(models.Model):
    """A US city/town with its coordinates, from the Census Gazetteer.

    Used to geocode fuel stations at import time and the trip's start/finish
    at request time, so neither needs a geocoding API call.
    """

    state = models.CharField(max_length=2)
    name = models.CharField(max_length=128)
    # Normalised name used for lookups, e.g. "St. Louis city" -> "stlouis".
    search_key = models.CharField(max_length=128)
    lat = models.FloatField()
    lng = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["state", "search_key"], name="unique_place_per_state"),
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.state}"


class FuelStation(models.Model):
    """A truck stop from the provided fuel price list, geocoded to its city."""

    opis_id = models.PositiveIntegerField(unique=True, help_text="OPIS Truckstop ID")
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=128)
    state = models.CharField(max_length=2)
    rack_id = models.PositiveIntegerField()
    retail_price = models.DecimalField(max_digits=7, decimal_places=4, help_text="USD per gallon")
    lat = models.FloatField()
    lng = models.FloatField()

    class Meta:
        indexes = [models.Index(fields=["state", "city"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.city}, {self.state}) ${self.retail_price}"
