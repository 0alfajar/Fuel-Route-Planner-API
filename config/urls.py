from django.contrib import admin
from django.urls import include, path

from trips.views import HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("api/v1/", include("trips.urls")),
    path("admin/", admin.site.urls),
]
