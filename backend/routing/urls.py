from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health_check, name="health_check"),
    path("geocode/", views.geocode_search, name="geocode_search"),
    path("routes/plan/", views.plan_routes, name="plan_routes"),
    path("weather/heatmap/", views.weather_heatmap, name="weather_heatmap"),
]
