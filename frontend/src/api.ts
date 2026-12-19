import type {
  CorridorBounds,
  GeoPlace,
  HeatmapResponse,
  RoutePlanResponse,
  TripPlanRequest,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE || "";

export async function searchLocations(query: string): Promise<GeoPlace[]> {
  if (query.trim().length < 2) return [];
  const resp = await fetch(
    `${API_BASE}/api/geocode/?q=${encodeURIComponent(query.trim())}`
  );
  if (!resp.ok) return [];
  const data = await resp.json();
  return data.results || [];
}

export async function planTripRoutes(
  payload: TripPlanRequest
): Promise<RoutePlanResponse> {
  const resp = await fetch(`${API_BASE}/api/routes/plan/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.error || "Failed to calculate routes");
  }
  return data as RoutePlanResponse;
}

export async function fetchCorridorHeatmap(params: {
  bounds: CorridorBounds;
  departure_time: string;
  load_weight_lbs: number;
  hours?: number;
}): Promise<HeatmapResponse> {
  const resp = await fetch(`${API_BASE}/api/weather/heatmap/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      min_lat: params.bounds.min_lat,
      max_lat: params.bounds.max_lat,
      min_lon: params.bounds.min_lon,
      max_lon: params.bounds.max_lon,
      departure_time: params.departure_time,
      load_weight_lbs: params.load_weight_lbs,
      hours: params.hours ?? 48,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.error || "Failed to fetch weather heatmap");
  }
  return data as HeatmapResponse;
}
