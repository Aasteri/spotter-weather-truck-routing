from dataclasses import dataclass
from typing import Any

RISK_LEVELS = ("low", "moderate", "high", "severe", "no_travel")

RISK_SCORES: dict[str, int] = {
    "low": 1,
    "moderate": 2,
    "high": 3,
    "severe": 4,
    "no_travel": 5,
}

RISK_LABELS: dict[str, str] = {
    "low": "Low",
    "moderate": "Moderate",
    "high": "High",
    "severe": "Severe",
    "no_travel": "No Travel",
}


def classify_wind(wind_mph: float, load_weight_lbs: float) -> tuple[str, list[str]]:
    """
    Classify wind risk and apply heavy-load overrides:
    - < 25 mph: Low
    - 25-34 mph: Moderate
    - 35-44 mph: High (Severe if load > 40,000 lb)
    - 45-54 mph: Severe (No Travel if load > 30,000 lb)
    - >= 55 mph: No Travel for any load
    """
    reasons: list[str] = []
    if wind_mph >= 55.0:
        reasons.append(f"Wind {wind_mph:.1f} mph (>= 55 mph): No Travel for any load")
        return "no_travel", reasons

    if wind_mph >= 45.0:
        if load_weight_lbs > 30000.0:
            reasons.append(
                f"Wind {wind_mph:.1f} mph (45-54 mph) + load {load_weight_lbs:,.0f} lb (> 30,000 lb): No Travel"
            )
            return "no_travel", reasons
        reasons.append(f"Wind {wind_mph:.1f} mph (45-54 mph): Severe")
        return "severe", reasons

    if wind_mph >= 35.0:
        if load_weight_lbs > 40000.0:
            reasons.append(
                f"Wind {wind_mph:.1f} mph (35-44 mph) + load {load_weight_lbs:,.0f} lb (> 40,000 lb): Severe"
            )
            return "severe", reasons
        reasons.append(f"Wind {wind_mph:.1f} mph (35-44 mph): High")
        return "high", reasons

    if wind_mph >= 25.0:
        reasons.append(f"Wind {wind_mph:.1f} mph (25-34 mph): Moderate")
        return "moderate", reasons

    return "low", reasons


def classify_rain(rain_in_hr: float) -> tuple[str, list[str]]:
    """
    Classify rainfall rate (in/hr):
    - < 0.10: Low
    - 0.10-0.25: Moderate
    - > 0.25-0.50: High
    - > 0.50-1.00: Severe
    - > 1.00: No Travel
    """
    if rain_in_hr > 1.00:
        return "no_travel", [f"Rain {rain_in_hr:.2f} in/hr (> 1.00): No Travel"]
    if rain_in_hr > 0.50:
        return "severe", [f"Rain {rain_in_hr:.2f} in/hr (0.50-1.00): Severe"]
    if rain_in_hr > 0.25:
        return "high", [f"Rain {rain_in_hr:.2f} in/hr (0.25-0.50): High"]
    if rain_in_hr >= 0.10:
        return "moderate", [f"Rain {rain_in_hr:.2f} in/hr (0.10-0.25): Moderate"]
    return "low", []


def classify_snow(snow_in_hr: float) -> tuple[str, list[str]]:
    """
    Classify snowfall rate (in/hr):
    - < 0.5: Low
    - 0.5-1.0: Moderate
    - > 1.0-2.0: High
    - > 2.0-3.0: Severe
    - > 3.0: No Travel
    """
    if snow_in_hr > 3.0:
        return "no_travel", [f"Snow {snow_in_hr:.2f} in/hr (> 3.0): No Travel"]
    if snow_in_hr > 2.0:
        return "severe", [f"Snow {snow_in_hr:.2f} in/hr (2.0-3.0): Severe"]
    if snow_in_hr > 1.0:
        return "high", [f"Snow {snow_in_hr:.2f} in/hr (1.0-2.0): High"]
    if snow_in_hr >= 0.5:
        return "moderate", [f"Snow {snow_in_hr:.2f} in/hr (0.5-1.0): Moderate"]
    return "low", []


@dataclass(frozen=True)
class RiskAssessment:
    level: str
    score: int
    label: str
    wind_risk: str
    rain_risk: str
    snow_risk: str
    load_override_applied: bool
    reasons: list[str]


def assess_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: float,
) -> RiskAssessment:
    wind_level, wind_reasons = classify_wind(wind_mph, load_weight_lbs)
    rain_level, rain_reasons = classify_rain(rain_in_hr)
    snow_level, snow_reasons = classify_snow(snow_in_hr)

    base_wind_level, _ = classify_wind(wind_mph, 0.0)
    load_override = RISK_SCORES[wind_level] > RISK_SCORES[base_wind_level]

    overall = max(
        (wind_level, rain_level, snow_level),
        key=lambda lvl: RISK_SCORES[lvl],
    )
    reasons = wind_reasons + rain_reasons + snow_reasons
    if not reasons:
        reasons = ["Clear or mild conditions along this segment"]

    return RiskAssessment(
        level=overall,
        score=RISK_SCORES[overall],
        label=RISK_LABELS[overall],
        wind_risk=wind_level,
        rain_risk=rain_level,
        snow_risk=snow_level,
        load_override_applied=load_override,
        reasons=reasons,
    )


def summarize_route_risk(checkpoints: list[dict[str, Any]], total_distance_miles: float) -> dict[str, Any]:
    miles_by_level = {lvl: 0.0 for lvl in RISK_LEVELS}
    weighted_score_sum = 0.0
    total_weight = 0.0
    max_level = "low"
    load_override_count = 0

    for cp in checkpoints:
        seg_miles = float(cp.get("segment_miles", 0.0))
        level = cp["risk"]["level"]
        score = RISK_SCORES[level]
        miles_by_level[level] += seg_miles
        weighted_score_sum += score * seg_miles
        total_weight += seg_miles
        if score > RISK_SCORES[max_level]:
            max_level = level
        if cp["risk"].get("load_override_applied"):
            load_override_count += 1

    if total_weight > 0:
        avg_risk = weighted_score_sum / total_weight
    elif checkpoints:
        avg_risk = sum(RISK_SCORES[cp["risk"]["level"]] for cp in checkpoints) / len(checkpoints)
    else:
        avg_risk = 1.0

    return {
        "no_travel_miles": round(miles_by_level["no_travel"], 1),
        "severe_miles": round(miles_by_level["severe"], 1),
        "high_miles": round(miles_by_level["high"], 1),
        "moderate_miles": round(miles_by_level["moderate"], 1),
        "low_miles": round(miles_by_level["low"], 1),
        "average_risk_score": round(avg_risk, 3),
        "max_risk_level": max_level,
        "max_risk_label": RISK_LABELS[max_level],
        "has_no_travel": miles_by_level["no_travel"] > 0.0,
        "load_override_checkpoints": load_override_count,
        "total_distance_miles": round(total_distance_miles, 1),
    }


def _format_duration(seconds: float) -> str:
    total_mins = int(round(seconds / 60))
    hours, mins = divmod(total_mins, 60)
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m"


def rank_routes(routes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Rank routes according to preference order:
    0. Fewest No Travel miles (safety gate above Severe)
    1. Fewest Severe miles
    2. Fewest High miles
    3. Lowest average risk
    4. Shortest travel time
    """
    ranked = sorted(
        routes,
        key=lambda r: (
            r["risk_summary"]["no_travel_miles"],
            r["risk_summary"]["severe_miles"],
            r["risk_summary"]["high_miles"],
            r["risk_summary"]["average_risk_score"],
            r["duration_seconds"],
        ),
    )

    for idx, route in enumerate(ranked, start=1):
        route["rank"] = idx
        route["recommended"] = idx == 1
        rs = route["risk_summary"]
        if idx == 1:
            if rs["has_no_travel"]:
                route["recommendation_reason"] = (
                    f"Best available option, but caution: {rs['no_travel_miles']} mi rated No Travel. "
                    f"Consider delaying departure."
                )
            else:
                route["recommendation_reason"] = (
                    f"Lowest weather risk profile: {rs['severe_miles']} Severe mi, "
                    f"{rs['high_miles']} High mi, avg risk {rs['average_risk_score']:.2f}, "
                    f"travel time {_format_duration(route['duration_seconds'])}."
                )
        else:
            best = ranked[0]
            best_rs = best["risk_summary"]
            if rs["no_travel_miles"] > best_rs["no_travel_miles"]:
                diff = rs["no_travel_miles"] - best_rs["no_travel_miles"]
                route["recommendation_reason"] = f"{diff:.1f} more No Travel miles than the recommended route."
            elif rs["severe_miles"] > best_rs["severe_miles"]:
                diff = rs["severe_miles"] - best_rs["severe_miles"]
                route["recommendation_reason"] = f"{diff:.1f} more Severe miles than the recommended route."
            elif rs["high_miles"] > best_rs["high_miles"]:
                diff = rs["high_miles"] - best_rs["high_miles"]
                route["recommendation_reason"] = f"{diff:.1f} more High-risk miles than the recommended route."
            elif rs["average_risk_score"] > best_rs["average_risk_score"]:
                route["recommendation_reason"] = (
                    f"Higher average risk ({rs['average_risk_score']:.2f} vs {best_rs['average_risk_score']:.2f})."
                )
            else:
                extra_mins = int(round((route["duration_seconds"] - best["duration_seconds"]) / 60))
                route["recommendation_reason"] = f"{max(extra_mins, 1)} min slower with similar weather risk."

    return ranked
