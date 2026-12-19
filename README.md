# Weather-Aware Truck Routing

A React + Django web application that helps truck drivers choose the safest route based on ETA-aligned weather forecasts, load weight rules, and travel time.

## Key Features

- **3 Road Route Options**: Queries OSRM for up to 3 drivable alternatives. When OSRM returns fewer than 3 direct options, the backend synthesizes perpendicular detour waypoints so drivers always compare 3 distinct road corridors.
- **ETA-Aligned Weather Sampling (10 / 25 / 50 miles)**: Walks each route polyline using Haversine distance, computes the truck's estimated arrival time (ETA) at every checkpoint, and fetches hourly wind, rain, snow, and temperature forecasts from Open-Meteo for that exact hour.
- **Exact Risk & Heavy-Load Rules**:
  - **Wind**: Low (<25 mph), Moderate (25-34), High (35-44), Severe (45-54), No Travel (>=55 mph for any load).
  - **Rain**: Low (<0.10 in/hr), Moderate (0.10-0.25), High (0.25-0.50), Severe (0.50-1.00), No Travel (>1.00 in/hr).
  - **Snow**: Low (<0.5 in/hr), Moderate (0.5-1.0), High (1.0-2.0), Severe (2.0-3.0), No Travel (>3.0 in/hr).
  - **Load Overrides**: Wind 45-54 mph + load >30,000 lb upgrades to **No Travel**; Wind 35-44 mph + load >40,000 lb upgrades to **Severe**.
- **Route Recommendation Ranking**: Orders routes by (0) fewest No Travel miles, (1) fewest Severe miles, (2) fewest High miles, (3) lowest distance-weighted average risk score, and (4) shortest travel time.
- **Smooth 0-48 Hour Corridor Weather Heatmap**: Custom Leaflet HTML5 Canvas layer using bilinear interpolation over a 6x7 corridor grid (49 hourly frames). Scrubbing the slider or playing the 48-hour forecast runs locally at 60fps with zero extra network calls. Switch between Combined Risk, Wind, Rain, and Snow overlays.
- **No Paid API Keys Required**: Uses free, public OSRM, Open-Meteo, and Nominatim APIs with server-side spatial TTL caching and parallel batching.

## Project Structure

```
spotter-truck-routing/
├── backend/
│   ├── config/                 # Django settings, URLs, WSGI, SPA static serving
│   ├── routing/
│   │   ├── services/
│   │   │   ├── cache.py        # Thread-safe TTL cache
│   │   │   ├── geocoding.py    # Nominatim + Open-Meteo geocoding
│   │   │   ├── osrm.py         # OSRM 3-route generator with detour synthesis
│   │   │   ├── checkpoints.py  # Haversine sampling (10/25/50 mi) + ETA & segment miles
│   │   │   ├── weather.py      # Open-Meteo batched hourly fetcher + 48h heatmap grid
│   │   │   └── risk.py         # Risk thresholds, load overrides, route ranking
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── urls.py
│   │   └── tests.py            # Automated unit & API tests
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── TripForm.tsx
│   │   │   ├── RouteSummaryList.tsx
│   │   │   ├── RouteMap.tsx
│   │   │   ├── WeatherHeatmapLayer.ts
│   │   │   ├── HeatmapControls.tsx
│   │   │   └── CheckpointTable.tsx
│   │   ├── api.ts
│   │   ├── types.ts
│   │   └── App.tsx
│   └── package.json
├── render.yaml                 # One-click free Render deployment config
├── Procfile
└── LOOM_GUIDE.md
```

## Local Setup

### 1. Backend (Django + DRF)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver 8000
```

### 2. Frontend (React + Vite + TypeScript)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to Django on port 8000.

### 3. Production Build (Single-Service Mode)

Django serves the compiled React bundle via WhiteNoise:

```bash
cd frontend && npm run build
cd ../backend && python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

## Running Tests

```bash
cd backend
.venv/bin/python manage.py test routing -v 2
```

Tests cover all wind/rain/snow thresholds, heavy-load overrides, 10/25/50-mile checkpoint spacing and ETA math, distance-weighted route summaries, ranking tie-breakers, and end-to-end API behavior.

## API Reference

- `GET /api/health/`: Service health check.
- `GET /api/geocode/?q=<query>`: Location autocomplete (Nominatim + Open-Meteo fallback).
- `POST /api/routes/plan/`:
  - Body: `{ origin, destination, departure_time, load_weight_lbs, interval_miles (10|25|50) }` (optional pre-geocoded `origin_lat/lon`, `destination_lat/lon`).
  - Returns 3 ranked routes with polylines, ETA-matched checkpoints, weather, risk assessments, summaries, and corridor bounds.
- `POST /api/weather/heatmap/`:
  - Body: `{ min_lat, max_lat, min_lon, max_lon, departure_time, load_weight_lbs, hours (1..48) }`.
  - Returns a 6x7 spatial grid with 49 hourly frames (wind, rain, snow, combined risk).

## Deployment

This repository includes a `render.yaml` blueprint for free-tier hosting on Render:
1. Push the repository to GitHub.
2. In Render, click **New -> Blueprint** and select the repository.
3. Render builds the React frontend, installs Python dependencies, collects static files, and launches Gunicorn automatically.
