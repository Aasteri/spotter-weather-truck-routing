# Loom Walkthrough Outline (5-8 Minutes)

A concise structure for recording the Spotter AI assessment walkthrough.

## 1. Quick Intro & Live Demo (2 min)
- Open the hosted app and pick a corridor (for example, Chicago, IL to Denver, CO) with a heavy load (42,000 lb) and 25-mile sampling.
- Click **Analyze Safest Routes**. Point out the 3 distinct road routes on the map, the Recommended badge on Route #1, and the risk breakdown bars on each route card.
- Click a couple of color-coded checkpoint markers on the map to show the popup: mile marker, ETA, wind/rain/snow values, risk badge, and rule explanation.
- Open the bottom **Checkpoints** drawer to show the full ETA weather table.

## 2. Sampling Intervals & Heavy-Load Rules (1.5 min)
- Switch the sampling interval between **10 mi**, **25 mi**, and **50 mi** to show checkpoint density updating cleanly.
- Explain how load weight changes risk classification:
  - >=55 mph wind is No Travel for any load.
  - 45-54 mph wind + >30,000 lb upgrades from Severe to No Travel.
  - 35-44 mph wind + >40,000 lb upgrades from High to Severe.

## 3. 0-48 Hour Corridor Weather Heatmap (1.5 min)
- Drag the **0-48h forecast slider** and press **Play** to demonstrate smooth 60fps animation with no loading flicker.
- Switch metrics between **Risk**, **Wind**, **Rain**, and **Snow**, and adjust opacity/visibility.
- Briefly explain why it is fast: the backend fetches all 49 hourly frames for a 6x7 corridor grid in a single batched Open-Meteo request, and the frontend renders a bilinear-interpolated HTML5 Canvas layer directly in Leaflet.

## 4. Architecture & Code Quality (1.5 min)
- Walk briefly through `backend/routing/services/`:
  - `osrm.py`: guarantees 3 distinct road routes via perpendicular detour waypoints if OSRM returns fewer than 3.
  - `checkpoints.py`: Haversine polyline walking with exact Voronoi segment-mile attribution so Severe/High/Low miles sum to total route distance.
  - `weather.py`: spatial TTL cache + parallel batched Open-Meteo requests.
  - `risk.py`: pure, easily testable threshold functions and exact ranking priority order.
- Run `python manage.py test routing -v 2` (or mention the 11 passing automated tests) and show `WeatherHeatmapLayer.ts` on the frontend.

## 5. Wrap-Up & Trade-Offs (30 sec)
- Mention key trade-offs: free public APIs (OSRM + Open-Meteo + Nominatim) keep the app zero-key and reliable out of the box; for production fleet scale, swapping in a truck-specific routing profile (bridge clearances, hazmat restrictions) and Redis-backed caching would be straightforward thanks to the modular service layer.
