from django.contrib import admin

from .models import FuelStation, Place


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = ["opis_id", "name", "city", "state", "retail_price"]
    list_filter = ["state"]
    search_fields = ["name", "city", "opis_id"]
    ordering = ["retail_price"]


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ["name", "state", "lat", "lng"]
    list_filter = ["state"]
    search_fields = ["name", "search_key"]
