from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any
import requests

from .cache import api_cache
from .risk import assess_checkpoint_risk

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 45

WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


def _coord_cache_key(lat: float, lon: float, forecast_days: int) -> str:
    return f"om:{round(lat * 20) / 20:.2f},{round(lon * 20) / 20:.2f}:d{forecast_days}"


def _fetch_open_meteo_batch(
    coords: list[tuple[float, float]],
    forecast_days: int = 7,
) -> list[dict[str, Any]]:
    if not coords:
        return []

    params = {
        "latitude": ",".join(f"{lat:.4f}" for lat, _ in coords),
        "longitude": ",".join(f"{lon:.4f}" for _, lon in coords),
        "hourly": "wind_speed_10m,rain,snowfall,temperature_2m,weather_code",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "temperature_unit": "fahrenheit",
        "timezone": "UTC",
        "forecast_days": forecast_days,
    }
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict):
        return [data]
    return data


def fetch_hourly_forecasts(
    coords: list[tuple[float, float]],
    forecast_days: int = 7,
) -> list[dict[str, Any]]:
    """
    Fetch hourly Open-Meteo forecasts for a list of (lat, lon) points using
    spatial TTL caching and parallel batching.
    """
    results: list[dict[str, Any] | None] = [None] * len(coords)
    key_to_indices: dict[str, list[int]] = {}
    unique_missing: list[tuple[str, tuple[float, float]]] = []

    for idx, (lat, lon) in enumerate(coords):
        ck = _coord_cache_key(lat, lon, forecast_days)
        cached = api_cache.get(ck)
        if cached is not None:
            results[idx] = cached
        else:
            if ck not in key_to_indices:
                key_to_indices[ck] = []
                unique_missing.append((ck, (lat, lon)))
            key_to_indices[ck].append(idx)

    if unique_missing:
        batches = [
            unique_missing[i : i + BATCH_SIZE]
            for i in range(0, len(unique_missing), BATCH_SIZE)
        ]

        def run_batch(batch: list[tuple[str, tuple[float, float]]]) -> list[tuple[str, dict[str, Any]]]:
            pts = [pt for _, pt in batch]
            fetched = _fetch_open_meteo_batch(pts, forecast_days=forecast_days)
            return [(batch[i][0], fetched[i]) for i in range(len(batch))]

        with ThreadPoolExecutor(max_workers=min(4, len(batches))) as pool:
            for batch_result in pool.map(run_batch, batches):
                for ck, payload in batch_result:
                    api_cache.set(ck, payload, ttl_seconds=900)
                    for target_idx in key_to_indices[ck]:
                        results[target_idx] = payload

    return [r if r is not None else {} for r in results]


def extract_weather_at_eta(forecast: dict[str, Any], eta_iso: str) -> dict[str, Any]:
    """Match a checkpoint UTC ETA to the closest hourly forecast slot."""
    hourly = forecast.get("hourly") or {}
    times: list[str] = hourly.get("time") or []
    if not times:
        return {
            "wind_mph": 0.0,
            "rain_in_hr": 0.0,
            "snow_in_hr": 0.0,
            "temperature_f": 60.0,
            "weather_code": 0,
            "condition": "Unknown",
            "forecast_time": eta_iso,
        }

    eta_dt = datetime.fromisoformat(eta_iso)
    if eta_dt.tzinfo is None:
        eta_dt = eta_dt.replace(tzinfo=timezone.utc)
    else:
        eta_dt = eta_dt.astimezone(timezone.utc)

    first_dt = datetime.fromisoformat(times[0]).replace(tzinfo=timezone.utc)
    hours_diff = int(round((eta_dt - first_dt).total_seconds() / 3600.0))
    idx = max(0, min(len(times) - 1, hours_diff))

    wind = float((hourly.get("wind_speed_10m") or [0.0])[idx] or 0.0)
    rain = float((hourly.get("rain") or [0.0])[idx] or 0.0)
    snow = float((hourly.get("snowfall") or [0.0])[idx] or 0.0)
    temp = float((hourly.get("temperature_2m") or [60.0])[idx] or 60.0)
    code = int((hourly.get("weather_code") or [0])[idx] or 0)

    return {
        "wind_mph": round(wind, 1),
        "rain_in_hr": round(rain, 3),
        "snow_in_hr": round(snow, 3),
        "temperature_f": round(temp, 1),
        "weather_code": code,
        "condition": WMO_DESCRIPTIONS.get(code, "Clear"),
        "forecast_time": times[idx] + "Z",
    }


def build_corridor_heatmap(
    bounds: dict[str, float],
    start_time: datetime,
    load_weight_lbs: float,
    hours: int = 48,
    grid_rows: int = 6,
    grid_cols: int = 7,
) -> dict[str, Any]:
    """
    Build a 0-48 hour weather heatmap grid over the trip corridor.
    Returns compact arrays for smooth 60fps client-side Canvas rendering.
    """
    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)
    else:
        start_time = start_time.astimezone(timezone.utc)

    min_lat = bounds["min_lat"]
    max_lat = bounds["max_lat"]
    min_lon = bounds["min_lon"]
    max_lon = bounds["max_lon"]

    lat_pad = max(0.35, (max_lat - min_lat) * 0.18)
    lon_pad = max(0.35, (max_lon - min_lon) * 0.18)
    min_lat = max(-85.0, min_lat - lat_pad)
    max_lat = min(85.0, max_lat + lat_pad)
    min_lon = max(-179.5, min_lon - lon_pad)
    max_lon = min(179.5, max_lon + lon_pad)

    lats = [
        min_lat + (max_lat - min_lat) * (r / max(grid_rows - 1, 1))
        for r in range(grid_rows)
    ]
    lons = [
        min_lon + (max_lon - min_lon) * (c / max(grid_cols - 1, 1))
        for c in range(grid_cols)
    ]

    grid_coords: list[tuple[float, float]] = [
        (round(lat, 4), round(lon, 4)) for lat in lats for lon in lons
    ]

    now_utc = datetime.now(timezone.utc)
    days_ahead = max(
        3,
        min(14, int(((start_time + timedelta(hours=hours)) - now_utc).total_seconds() // 86400) + 3),
    )
    forecasts = fetch_hourly_forecasts(grid_coords, forecast_days=days_ahead)

    start_hour = start_time.replace(minute=0, second=0, microsecond=0)
    frame_times = [(start_hour + timedelta(hours=h)).isoformat() for h in range(hours + 1)]

    points_payload: list[dict[str, Any]] = []
    for (lat, lon), fc in zip(grid_coords, forecasts):
        hourly = fc.get("hourly") or {}
        times: list[str] = hourly.get("time") or []
        if not times:
            zeros = [0.0] * (hours + 1)
            points_payload.append(
                {
                    "lat": lat,
                    "lon": lon,
                    "wind": zeros,
                    "rain": zeros,
                    "snow": zeros,
                    "risk": [1] * (hours + 1),
                }
            )
            continue

        first_dt = datetime.fromisoformat(times[0]).replace(tzinfo=timezone.utc)
        base_idx = int(round((start_hour - first_dt).total_seconds() / 3600.0))

        winds_src = hourly.get("wind_speed_10m") or []
        rains_src = hourly.get("rain") or []
        snows_src = hourly.get("snowfall") or []

        wind_arr: list[float] = []
        rain_arr: list[float] = []
        snow_arr: list[float] = []
        risk_arr: list[int] = []

        for h in range(hours + 1):
            i = max(0, min(len(times) - 1, base_idx + h))
            w = float(winds_src[i] or 0.0) if i < len(winds_src) else 0.0
            r = float(rains_src[i] or 0.0) if i < len(rains_src) else 0.0
            s = float(snows_src[i] or 0.0) if i < len(snows_src) else 0.0
            assessment = assess_checkpoint_risk(w, r, s, load_weight_lbs)
            wind_arr.append(round(w, 1))
            rain_arr.append(round(r, 3))
            snow_arr.append(round(s, 3))
            risk_arr.append(assessment.score)

        points_payload.append(
            {
                "lat": lat,
                "lon": lon,
                "wind": wind_arr,
                "rain": rain_arr,
                "snow": snow_arr,
                "risk": risk_arr,
            }
        )

    return {
        "bounds": {
            "min_lat": round(min_lat, 4),
            "max_lat": round(max_lat, 4),
            "min_lon": round(min_lon, 4),
            "max_lon": round(max_lon, 4),
        },
        "grid_rows": grid_rows,
        "grid_cols": grid_cols,
        "hours": hours,
        "frame_times": frame_times,
        "points": points_payload,
    }
