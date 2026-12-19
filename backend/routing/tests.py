from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from routing.services.checkpoints import sample_route_checkpoints
from routing.services.risk import (
    assess_checkpoint_risk,
    classify_rain,
    classify_snow,
    classify_wind,
    rank_routes,
    summarize_route_risk,
)
from routing.services.weather import extract_weather_at_eta


class RiskThresholdTests(SimpleTestCase):
    def test_wind_thresholds_light_load(self):
        self.assertEqual(classify_wind(0.0, 20000)[0], "low")
        self.assertEqual(classify_wind(24.9, 20000)[0], "low")
        self.assertEqual(classify_wind(25.0, 20000)[0], "moderate")
        self.assertEqual(classify_wind(34.9, 20000)[0], "moderate")
        self.assertEqual(classify_wind(35.0, 20000)[0], "high")
        self.assertEqual(classify_wind(44.9, 20000)[0], "high")
        self.assertEqual(classify_wind(45.0, 20000)[0], "severe")
        self.assertEqual(classify_wind(54.9, 20000)[0], "severe")
        self.assertEqual(classify_wind(55.0, 20000)[0], "no_travel")
        self.assertEqual(classify_wind(70.0, 5000)[0], "no_travel")

    def test_heavy_load_wind_overrides(self):
        # 45-54 mph + > 30,000 lb -> No Travel
        r_at_30k = assess_checkpoint_risk(48.0, 0.0, 0.0, 30000)
        self.assertEqual(r_at_30k.level, "severe")
        self.assertFalse(r_at_30k.load_override_applied)

        r_over_30k = assess_checkpoint_risk(48.0, 0.0, 0.0, 30001)
        self.assertEqual(r_over_30k.level, "no_travel")
        self.assertTrue(r_over_30k.load_override_applied)

        # 35-44 mph + > 40,000 lb -> Severe
        r_at_40k = assess_checkpoint_risk(38.0, 0.0, 0.0, 40000)
        self.assertEqual(r_at_40k.level, "high")
        self.assertFalse(r_at_40k.load_override_applied)

        r_over_40k = assess_checkpoint_risk(38.0, 0.0, 0.0, 40001)
        self.assertEqual(r_over_40k.level, "severe")
        self.assertTrue(r_over_40k.load_override_applied)

        # >= 55 mph -> No Travel for any load (not a load override, universal rule)
        r_55_light = assess_checkpoint_risk(55.0, 0.0, 0.0, 10000)
        self.assertEqual(r_55_light.level, "no_travel")
        self.assertFalse(r_55_light.load_override_applied)

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.0)[0], "low")
        self.assertEqual(classify_rain(0.09)[0], "low")
        self.assertEqual(classify_rain(0.10)[0], "moderate")
        self.assertEqual(classify_rain(0.25)[0], "moderate")
        self.assertEqual(classify_rain(0.26)[0], "high")
        self.assertEqual(classify_rain(0.50)[0], "high")
        self.assertEqual(classify_rain(0.51)[0], "severe")
        self.assertEqual(classify_rain(1.00)[0], "severe")
        self.assertEqual(classify_rain(1.01)[0], "no_travel")

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.0)[0], "low")
        self.assertEqual(classify_snow(0.49)[0], "low")
        self.assertEqual(classify_snow(0.50)[0], "moderate")
        self.assertEqual(classify_snow(1.00)[0], "moderate")
        self.assertEqual(classify_snow(1.01)[0], "high")
        self.assertEqual(classify_snow(2.00)[0], "high")
        self.assertEqual(classify_snow(2.01)[0], "severe")
        self.assertEqual(classify_snow(3.00)[0], "severe")
        self.assertEqual(classify_snow(3.01)[0], "no_travel")

    def test_combined_takes_worst_condition(self):
        res = assess_checkpoint_risk(wind_mph=12.0, rain_in_hr=0.60, snow_in_hr=0.2, load_weight_lbs=25000)
        self.assertEqual(res.level, "severe")
        self.assertEqual(res.rain_risk, "severe")
        self.assertEqual(res.wind_risk, "low")
        self.assertEqual(res.snow_risk, "low")


class CheckpointSamplingTests(SimpleTestCase):
    def test_sampling_intervals_10_25_50_and_eta(self):
        # Straight line roughly 100 miles along longitude
        polyline = [[40.0, -90.0], [40.0, -91.0], [40.0, -92.0]]
        dep = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
        total_miles = 105.0
        total_sec = 7200.0  # 2 hours

        for interval in (10, 25, 50):
            cps = sample_route_checkpoints(polyline, total_miles, total_sec, dep, interval_miles=interval)
            self.assertEqual(cps[0]["mile_marker"], 0.0)
            self.assertEqual(cps[-1]["mile_marker"], 105.0)
            # Check spacing between interior points
            for i in range(1, len(cps) - 1):
                self.assertAlmostEqual(cps[i]["mile_marker"], i * interval, places=1)
            # Segment miles sum to total distance
            seg_sum = sum(cp["segment_miles"] for cp in cps)
            self.assertAlmostEqual(seg_sum, total_miles, places=1)
            # Final ETA equals departure + duration
            final_eta = datetime.fromisoformat(cps[-1]["eta"])
            self.assertEqual(final_eta, dep + timedelta(seconds=total_sec))


class RouteRankingTests(SimpleTestCase):
    def _make_route(self, rid, no_travel, severe, high, avg, duration):
        return {
            "id": rid,
            "name": rid,
            "duration_seconds": duration,
            "risk_summary": {
                "no_travel_miles": no_travel,
                "severe_miles": severe,
                "high_miles": high,
                "moderate_miles": 0.0,
                "low_miles": 100.0,
                "average_risk_score": avg,
                "has_no_travel": no_travel > 0,
            },
        }

    def test_ranking_priority_order(self):
        routes = [
            self._make_route("has_severe", 0.0, 25.0, 0.0, 1.2, 3600),
            self._make_route("has_high", 0.0, 0.0, 25.0, 1.1, 3600),
            self._make_route("higher_avg", 0.0, 0.0, 0.0, 1.8, 3600),
            self._make_route("slower_clean", 0.0, 0.0, 0.0, 1.2, 5400),
            self._make_route("fastest_clean", 0.0, 0.0, 0.0, 1.2, 4200),
            self._make_route("has_no_travel", 10.0, 0.0, 0.0, 1.1, 3000),
        ]
        ranked = rank_routes(routes)
        order = [r["id"] for r in ranked]
        self.assertEqual(
            order,
            [
                "fastest_clean",
                "slower_clean",
                "higher_avg",
                "has_high",
                "has_severe",
                "has_no_travel",
            ],
        )
        self.assertTrue(ranked[0]["recommended"])
        self.assertFalse(ranked[1]["recommended"])

    def test_summarize_route_risk_weighted_average(self):
        cps = [
            {"segment_miles": 75.0, "risk": {"level": "low", "load_override_applied": False}},
            {"segment_miles": 25.0, "risk": {"level": "severe", "load_override_applied": True}},
        ]
        summary = summarize_route_risk(cps, 100.0)
        self.assertEqual(summary["low_miles"], 75.0)
        self.assertEqual(summary["severe_miles"], 25.0)
        self.assertAlmostEqual(summary["average_risk_score"], 1.75, places=3)
        self.assertEqual(summary["load_override_checkpoints"], 1)


class WeatherExtractionAndApiTests(SimpleTestCase):
    def test_extract_weather_at_eta(self):
        forecast = {
            "hourly": {
                "time": ["2026-12-20T12:00", "2026-12-20T13:00", "2026-12-20T14:00"],
                "wind_speed_10m": [10.0, 42.0, 15.0],
                "rain": [0.0, 0.3, 0.0],
                "snowfall": [0.0, 0.0, 1.2],
                "temperature_2m": [40.0, 38.0, 32.0],
                "weather_code": [0, 63, 73],
            }
        }
        w = extract_weather_at_eta(forecast, "2026-12-20T13:15:00+00:00")
        self.assertEqual(w["wind_mph"], 42.0)
        self.assertEqual(w["rain_in_hr"], 0.3)
        self.assertEqual(w["condition"], "Moderate rain")

    def test_health_endpoint(self):
        client = APIClient()
        resp = client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    @patch("routing.views.fetch_hourly_forecasts")
    @patch("routing.views.fetch_three_routes")
    def test_plan_routes_endpoint(self, mock_routes, mock_forecasts):
        mock_routes.return_value = [
            {
                "id": "route-1",
                "name": "Route 1: via I-80",
                "distance_miles": 100.0,
                "duration_seconds": 5400.0,
                "polyline": [[41.8, -87.6], [41.8, -89.6]],
            },
            {
                "id": "route-2",
                "name": "Route 2: via I-74",
                "distance_miles": 110.0,
                "duration_seconds": 6000.0,
                "polyline": [[41.8, -87.6], [41.0, -88.6], [41.8, -89.6]],
            },
            {
                "id": "route-3",
                "name": "Route 3: via US-20",
                "distance_miles": 115.0,
                "duration_seconds": 6300.0,
                "polyline": [[41.8, -87.6], [42.4, -88.6], [41.8, -89.6]],
            },
        ]

        def fake_forecasts(coords, forecast_days=7):
            out = []
            for idx, _ in enumerate(coords):
                # Make route 1 windy (46 mph -> No Travel with 35k lb), routes 2 & 3 calm
                wind = 46.0 if idx < 5 else 12.0
                out.append(
                    {
                        "hourly": {
                            "time": ["2026-12-20T12:00", "2026-12-20T13:00", "2026-12-20T14:00"],
                            "wind_speed_10m": [wind, wind, wind],
                            "rain": [0.0, 0.0, 0.0],
                            "snowfall": [0.0, 0.0, 0.0],
                            "temperature_2m": [45.0, 45.0, 45.0],
                            "weather_code": [0, 0, 0],
                        }
                    }
                )
            return out

        mock_forecasts.side_effect = fake_forecasts

        client = APIClient()
        resp = client.post(
            "/api/routes/plan/",
            {
                "origin": "Chicago, IL",
                "destination": "Davenport, IA",
                "origin_lat": 41.8,
                "origin_lon": -87.6,
                "destination_lat": 41.8,
                "destination_lon": -89.6,
                "departure_time": "2026-12-20T12:00:00Z",
                "load_weight_lbs": 35000,
                "interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 3)
        # Route 2 (calm, faster than route 3) should be recommended over windy route 1
        self.assertEqual(body["routes"][0]["id"], "route-2")
        self.assertTrue(body["routes"][0]["recommended"])
        # Route 1 should be ranked last because of No Travel miles
        self.assertEqual(body["routes"][-1]["id"], "route-1")
        self.assertTrue(body["routes"][-1]["risk_summary"]["has_no_travel"])
