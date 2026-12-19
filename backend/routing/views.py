from datetime import datetime, timedelta, timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import HeatmapRequestSerializer, RoutePlanRequestSerializer
from .services.checkpoints import sample_route_checkpoints
from .services.geocoding import geocode_place, search_places
from .services.osrm import RoutingError, fetch_three_routes
from .services.risk import assess_checkpoint_risk, rank_routes, summarize_route_risk
from .services.weather import (
    build_corridor_heatmap,
    extract_weather_at_eta,
    fetch_hourly_forecasts,
)


@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok", "service": "weather-aware-truck-routing"})


@api_view(["GET"])
def geocode_search(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})
    results = search_places(query, limit=5)
    return Response({"results": results})


@api_view(["POST"])
def plan_routes(request):
    serializer = RoutePlanRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": "Invalid request parameters", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    departure_time = data.get("departure_time") or datetime.now(timezone.utc)
    load_weight_lbs = float(data["load_weight_lbs"])
    interval_miles = int(data["interval_miles"])

    if "origin_lat" in data and "origin_lon" in data:
        origin_geo = {
            "name": data["origin"],
            "lat": float(data["origin_lat"]),
            "lon": float(data["origin_lon"]),
        }
    else:
        origin_geo = geocode_place(data["origin"])
        if not origin_geo:
            return Response(
                {"error": f"Could not geocode origin: '{data['origin']}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    if "destination_lat" in data and "destination_lon" in data:
        dest_geo = {
            "name": data["destination"],
            "lat": float(data["destination_lat"]),
            "lon": float(data["destination_lon"]),
        }
    else:
        dest_geo = geocode_place(data["destination"])
        if not dest_geo:
            return Response(
                {"error": f"Could not geocode destination: '{data['destination']}'"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    try:
        routes = fetch_three_routes(
            (origin_geo["lat"], origin_geo["lon"]),
            (dest_geo["lat"], dest_geo["lon"]),
        )
    except RoutingError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
    except Exception as exc:
        return Response(
            {"error": f"Routing service unavailable: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    if not routes:
        return Response(
            {"error": "No drivable routes found between origin and destination."},
            status=status.HTTP_404_NOT_FOUND,
        )

    all_coords: list[tuple[float, float]] = []
    route_cp_slices: list[tuple[int, int]] = []
    max_eta = departure_time

    for route in routes:
        cps = sample_route_checkpoints(
            polyline=route["polyline"],
            total_distance_miles=route["distance_miles"],
            total_duration_seconds=route["duration_seconds"],
            departure_time=departure_time,
            interval_miles=interval_miles,
        )
        route["checkpoints"] = cps
        start_idx = len(all_coords)
        for cp in cps:
            all_coords.append((cp["lat"], cp["lon"]))
            cp_eta = datetime.fromisoformat(cp["eta"])
            if cp_eta > max_eta:
                max_eta = cp_eta
        route_cp_slices.append((start_idx, len(all_coords)))

    now_utc = datetime.now(timezone.utc)
    days_needed = max(3, min(14, int((max_eta - now_utc).total_seconds() // 86400) + 3))
    try:
        forecasts = fetch_hourly_forecasts(all_coords, forecast_days=days_needed)
    except Exception as exc:
        return Response(
            {"error": f"Weather service unavailable: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    min_lat, max_lat = 90.0, -90.0
    min_lon, max_lon = 180.0, -180.0

    for route, (s_idx, e_idx) in zip(routes, route_cp_slices):
        route_forecasts = forecasts[s_idx:e_idx]
        for cp, fc in zip(route["checkpoints"], route_forecasts):
            weather = extract_weather_at_eta(fc, cp["eta"])
            assessment = assess_checkpoint_risk(
                wind_mph=weather["wind_mph"],
                rain_in_hr=weather["rain_in_hr"],
                snow_in_hr=weather["snow_in_hr"],
                load_weight_lbs=load_weight_lbs,
            )
            cp["weather"] = weather
            cp["risk"] = {
                "level": assessment.level,
                "score": assessment.score,
                "label": assessment.label,
                "wind_risk": assessment.wind_risk,
                "rain_risk": assessment.rain_risk,
                "snow_risk": assessment.snow_risk,
                "load_override_applied": assessment.load_override_applied,
                "reasons": assessment.reasons,
            }

        route["arrival_time"] = (
            departure_time + timedelta(seconds=route["duration_seconds"])
        ).isoformat()
        route["risk_summary"] = summarize_route_risk(
            route["checkpoints"], route["distance_miles"]
        )

        for lat, lon in route["polyline"]:
            if lat < min_lat:
                min_lat = lat
            if lat > max_lat:
                max_lat = lat
            if lon < min_lon:
                min_lon = lon
            if lon > max_lon:
                max_lon = lon

    ranked_routes = rank_routes(routes)

    return Response(
        {
            "origin": origin_geo,
            "destination": dest_geo,
            "departure_time": departure_time.isoformat(),
            "load_weight_lbs": load_weight_lbs,
            "interval_miles": interval_miles,
            "corridor_bounds": {
                "min_lat": round(min_lat, 4),
                "max_lat": round(max_lat, 4),
                "min_lon": round(min_lon, 4),
                "max_lon": round(max_lon, 4),
            },
            "routes": ranked_routes,
        }
    )


@api_view(["POST"])
def weather_heatmap(request):
    serializer = HeatmapRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": "Invalid heatmap parameters", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    departure_time = data.get("departure_time") or datetime.now(timezone.utc)
    bounds = {
        "min_lat": float(data["min_lat"]),
        "max_lat": float(data["max_lat"]),
        "min_lon": float(data["min_lon"]),
        "max_lon": float(data["max_lon"]),
    }

    try:
        heatmap = build_corridor_heatmap(
            bounds=bounds,
            start_time=departure_time,
            load_weight_lbs=float(data["load_weight_lbs"]),
            hours=int(data["hours"]),
        )
    except Exception as exc:
        return Response(
            {"error": f"Weather heatmap service unavailable: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    return Response(heatmap)
