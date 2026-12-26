from django.urls import path

from .views import TripPlanView

app_name = "trips"

urlpatterns = [
    path("route/", TripPlanView.as_view(), name="route"),
]
