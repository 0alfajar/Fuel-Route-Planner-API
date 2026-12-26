from rest_framework.renderers import TemplateHTMLRenderer


class TripMapRenderer(TemplateHTMLRenderer):
    """Renders the trip as an interactive map: ``/api/v1/route/?...&format=html``."""

    format = "html"
    template_name = "trips/map.html"
    exception_template_names = ["trips/map.html"]  # show errors on the same page

    def get_template_context(self, data, renderer_context):
        response = renderer_context["response"]
        if response.exception:
            return {"errors": _error_messages(data), "query": renderer_context["request"].query_params}
        return {"trip": data, "query": renderer_context["request"].query_params}


def _error_messages(data) -> list[str]:
    """Flatten DRF error payloads ({"detail": ...} or {"field": [...]}) into plain messages."""
    if isinstance(data, dict):
        return [message for value in data.values() for message in _error_messages(value)]
    if isinstance(data, list):
        return [message for value in data for message in _error_messages(value)]
    return [str(data)]
