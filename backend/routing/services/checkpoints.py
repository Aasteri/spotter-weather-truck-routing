import math
from datetime import datetime, timedelta, timezone
from typing import Any

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_MILES * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def sample_route_checkpoints(
    polyline: list[list[float]],
    total_distance_miles: float,
    total_duration_seconds: float,
    departure_time: datetime,
    interval_miles: int = 25,
) -> list[dict[str, Any]]:
    """
    Sample checkpoints along a route polyline every interval_miles (10, 25, or 50 miles),
    including Origin (mile 0) and Destination.
    Computes each checkpoint ETA and exact segment_miles attribution so segment_miles
    sum to total_distance_miles.
    """
    if not polyline:
        return []

    if departure_time.tzinfo is None:
        departure_time = departure_time.replace(tzinfo=timezone.utc)
    else:
        departure_time = departure_time.astimezone(timezone.utc)

    cum_dists: list[float] = [0.0]
    for i in range(1, len(polyline)):
        lat1, lon1 = polyline[i - 1]
        lat2, lon2 = polyline[i]
        cum_dists.append(cum_dists[-1] + haversine_miles(lat1, lon1, lat2, lon2))

    poly_total = cum_dists[-1]
    effective_total = total_distance_miles if total_distance_miles > 0 else poly_total
    scale = (effective_total / poly_total) if poly_total > 0 else 1.0

    targets: list[float] = [0.0]
    m = float(interval_miles)
    while m < effective_total - 0.5:
        targets.append(m)
        m += float(interval_miles)
    if effective_total > 0.1:
        targets.append(effective_total)

    raw_points: list[tuple[float, float, float]] = []
    seg_idx = 0
    for target_mile in targets:
        poly_target = target_mile / scale if scale > 0 else 0.0
        while seg_idx < len(cum_dists) - 2 and cum_dists[seg_idx + 1] < poly_target:
            seg_idx += 1

        d0 = cum_dists[seg_idx]
        d1 = cum_dists[seg_idx + 1] if seg_idx + 1 < len(cum_dists) else d0
        lat0, lon0 = polyline[seg_idx]
        lat1, lon1 = polyline[seg_idx + 1] if seg_idx + 1 < len(polyline) else (lat0, lon0)

        if d1 > d0:
            t = max(0.0, min(1.0, (poly_target - d0) / (d1 - d0)))
        else:
            t = 0.0
        lat = lat0 + (lat1 - lat0) * t
        lon = lon0 + (lon1 - lon0) * t
        raw_points.append((target_mile, lat, lon))

    checkpoints: list[dict[str, Any]] = []
    n = len(raw_points)
    for idx, (mile_marker, lat, lon) in enumerate(raw_points):
        progress = (mile_marker / effective_total) if effective_total > 0 else 0.0
        elapsed_seconds = total_duration_seconds * progress
        eta = departure_time + timedelta(seconds=elapsed_seconds)

        if n == 1:
            seg_miles = effective_total
        elif idx == 0:
            seg_miles = (raw_points[1][0] - mile_marker) / 2.0
        elif idx == n - 1:
            seg_miles = (mile_marker - raw_points[idx - 1][0]) / 2.0
        else:
            left = (mile_marker - raw_points[idx - 1][0]) / 2.0
            right = (raw_points[idx + 1][0] - mile_marker) / 2.0
            seg_miles = left + right

        checkpoints.append(
            {
                "index": idx,
                "mile_marker": round(mile_marker, 1),
                "segment_miles": round(seg_miles, 2),
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "elapsed_seconds": round(elapsed_seconds, 1),
                "eta": eta.isoformat(),
            }
        )

    return checkpoints
