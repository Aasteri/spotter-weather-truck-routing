import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any
import requests

from .cache import api_cache

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
METERS_PER_MILE = 1609.344


class RoutingError(Exception):
    pass


def _request_osrm(coords: list[tuple[float, float]], alternatives: int = 3) -> list[dict[str, Any]]:
    coord_str = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in coords)
    url = f"{OSRM_BASE_URL}/{coord_str}"
    params = {
        "alternatives": str(alternatives),
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") != "Ok":
        raise RoutingError(payload.get("message") or "OSRM returned no routes")
    return payload.get("routes") or []


def _offset_midpoint(
    origin: tuple[float, float],
    destination: tuple[float, float],
    fraction: float,
    side: int,
) -> tuple[float, float]:
    """
    Compute a perpendicular waypoint offset from the midpoint between origin and destination.
    side = +1 (north/east perpendicular) or -1 (south/west perpendicular).
    """
    lat1, lon1 = origin
    lat2, lon2 = destination
    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    length = math.hypot(dlat, dlon)
    if length < 1e-5:
        return (mid_lat + 0.05 * side, mid_lon)

    perp_lat = -dlon / length
    perp_lon = dlat / length

    offset = max(0.08, min(2.2, length * fraction))
    return (
        max(-85.0, min(85.0, mid_lat + perp_lat * offset * side)),
        max(-179.9, min(179.9, mid_lon + perp_lon * offset * side)),
    )


def _route_signature(route: dict[str, Any]) -> tuple[int, int, tuple[float, float]]:
    coords = route["geometry"]["coordinates"]
    mid = coords[len(coords) // 2] if coords else [0.0, 0.0]
    return (
        int(round(route["distance"] / 5000.0)),
        int(round(route["duration"] / 300.0)),
        (round(mid[1], 1), round(mid[0], 1)),
    )


def _is_distinct(candidate: dict[str, Any], existing: list[dict[str, Any]]) -> bool:
    cand_coords = candidate["geometry"]["coordinates"]
    if not cand_coords:
        return False
    c_mid = cand_coords[len(cand_coords) // 2]
    for ex in existing:
        ex_coords = ex["geometry"]["coordinates"]
        if not ex_coords:
            continue
        e_mid = ex_coords[len(ex_coords) // 2]
        mid_dist_deg = math.hypot(c_mid[1] - e_mid[1], c_mid[0] - e_mid[0])
        dist_diff_ratio = abs(candidate["distance"] - ex["distance"]) / max(ex["distance"], 1.0)
        if mid_dist_deg < 0.08 and dist_diff_ratio < 0.03:
            return False
    return True


def _extract_route_name(route: dict[str, Any], index: int) -> str:
    legs = route.get("legs") or []
    summaries = [leg.get("summary", "").strip() for leg in legs if leg.get("summary")]
    joined = " / ".join(dict.fromkeys(s for s in summaries if s))
    if joined:
        return f"Route {index}: via {joined}"
    return f"Route {index}"


def fetch_three_routes(
    origin: tuple[float, float],
    destination: tuple[float, float],
) -> list[dict[str, Any]]:
    """
    Fetch 3 distinct drivable route options from OSRM.
    If OSRM returns fewer than 3 alternatives directly, generate perpendicular detour
    waypoints to synthesize realistic alternate corridors.
    """
    cache_key = (
        f"osrm:{origin[0]:.4f},{origin[1]:.4f}->{destination[0]:.4f},{destination[1]:.4f}"
    )
    cached = api_cache.get(cache_key)
    if cached is not None:
        return cached

    raw_routes = _request_osrm([origin, destination], alternatives=3)
    selected: list[dict[str, Any]] = []
    seen_sigs: set[tuple[int, int, tuple[float, float]]] = set()

    for r in raw_routes:
        sig = _route_signature(r)
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            selected.append(r)
        if len(selected) == 3:
            break

    if len(selected) < 3:
        candidate_offsets = [
            (0.14, 1),
            (0.14, -1),
            (0.24, 1),
            (0.24, -1),
        ]

        def fetch_detour(offset_spec: tuple[float, int]) -> list[dict[str, Any]]:
            frac, side = offset_spec
            via = _offset_midpoint(origin, destination, frac, side)
            try:
                return _request_osrm([origin, via, destination], alternatives=1)
            except Exception:
                return []

        with ThreadPoolExecutor(max_workers=4) as pool:
            detour_batches = list(pool.map(fetch_detour, candidate_offsets))

        for batch in detour_batches:
            for cand in batch:
                if _is_distinct(cand, selected):
                    selected.append(cand)
                    if len(selected) == 3:
                        break
            if len(selected) == 3:
                break

        for batch in detour_batches:
            if len(selected) >= 3:
                break
            for cand in batch:
                if cand not in selected:
                    selected.append(cand)
                    if len(selected) >= 3:
                        break

    normalized: list[dict[str, Any]] = []
    for idx, r in enumerate(selected[:3], start=1):
        coords_lon_lat = r["geometry"]["coordinates"]
        polyline = [[round(pt[1], 5), round(pt[0], 5)] for pt in coords_lon_lat]
        distance_miles = r["distance"] / METERS_PER_MILE
        duration_seconds = float(r["duration"])
        normalized.append(
            {
                "id": f"route-{idx}",
                "name": _extract_route_name(r, idx),
                "distance_miles": round(distance_miles, 1),
                "duration_seconds": round(duration_seconds, 1),
                "polyline": polyline,
            }
        )

    if normalized:
        api_cache.set(cache_key, normalized, ttl_seconds=1800)
    return normalized
