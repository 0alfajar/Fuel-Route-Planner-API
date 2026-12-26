from django.views.generic import TemplateView
from rest_framework.exceptions import APIException
from rest_framework.renderers import BrowsableAPIRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from .presenters import serialize_trip
from .renderers import TripMapRenderer
from .serializers import TripQuerySerializer
from .services.fuel_planner import NoFuelPlanError
from .services.osrm import RoutingError
from .services.trip_planner import plan_trip


class RoutingUnavailable(APIException):
    status_code = 502
    default_detail = "The routing service is unavailable, please try again."
    default_code = "routing_unavailable"


class NoFuelPlan(APIException):
    status_code = 422
    default_detail = "This trip cannot be completed with the available fuel stations."
    default_code = "no_fuel_plan"


class TripPlanView(APIView):
    """Plan a trip between two US locations with the cheapest fuel stops.

    GET /api/v1/route/?start=Chicago, IL&finish=Denver, CO

    Locations are 'City, ST' or 'lat,lng'. Add `&format=html` to see the map.
    """

    renderer_classes = [JSONRenderer, BrowsableAPIRenderer, TripMapRenderer]

    def get(self, request):
        query = TripQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)

        try:
            plan = plan_trip(query.validated_data["start"], query.validated_data["finish"])
        except RoutingError as error:
            raise RoutingUnavailable(str(error)) from error
        except NoFuelPlanError as error:
            raise NoFuelPlan(str(error)) from error

        return Response(serialize_trip(plan))


class HomeView(TemplateView):
    """Landing page with a small form that opens the trip map."""

    template_name = "trips/map.html"
