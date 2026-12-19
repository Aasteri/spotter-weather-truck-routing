from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import include, path, re_path


def serve_spa(request):
    index_path = settings.FRONTEND_DIST / "index.html"
    if index_path.exists():
        return FileResponse(open(index_path, "rb"), content_type="text/html")
    return JsonResponse(
        {
            "status": "ok",
            "message": "Weather-Aware Truck Routing API. Run the React frontend in /frontend.",
        }
    )


urlpatterns = [
    path("api/", include("routing.urls")),
    re_path(r"^(?!api/|assets/).*$", serve_spa),
]
