from typing import Any, Optional
import requests

from .cache import api_cache

USER_AGENT = "SpotterWeatherTruckRouting/1.0 (https://github.com/Aasteri)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OPEN_METEO_GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"


def _search_nominatim(query: str, limit: int = 5) -> list[dict[str, Any]]:
    resp = requests.get(
        NOMINATIM_URL,
        params={"q": query, "format": "json", "limit": limit, "addressdetails": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=8,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    for item in data:
        results.append(
            {
                "name": item.get("display_name", query),
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
            }
        )
    return results


def _search_open_meteo(query: str, limit: int = 5) -> list[dict[str, Any]]:
    city_part = query.split(",")[0].strip()
    resp = requests.get(
        OPEN_METEO_GEO_URL,
        params={"name": city_part, "count": limit, "language": "en", "format": "json"},
        timeout=8,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    for item in data.get("results") or []:
        parts = [item.get("name"), item.get("admin1"), item.get("country")]
        label = ", ".join(p for p in parts if p)
        results.append(
            {
                "name": label or query,
                "lat": float(item["latitude"]),
                "lon": float(item["longitude"]),
            }
        )
    return results


def search_places(query: str, limit: int = 5) -> list[dict[str, Any]]:
    cleaned = query.strip()
    if not cleaned:
        return []

    cache_key = f"geo:{cleaned.lower()}:{limit}"
    cached = api_cache.get(cache_key)
    if cached is not None:
        return cached

    results: list[dict[str, Any]] = []
    try:
        results = _search_nominatim(cleaned, limit=limit)
    except Exception:
        results = []

    if not results:
        try:
            results = _search_open_meteo(cleaned, limit=limit)
        except Exception:
            results = []

    if results:
        api_cache.set(cache_key, results, ttl_seconds=3600)
    return results


def geocode_place(query: str) -> Optional[dict[str, Any]]:
    results = search_places(query, limit=1)
    return results[0] if results else None
