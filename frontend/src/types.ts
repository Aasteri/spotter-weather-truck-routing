export type RiskLevel = "low" | "moderate" | "high" | "severe" | "no_travel";

export type HeatmapMetric = "risk" | "wind" | "rain" | "snow";

export interface GeoPlace {
  name: string;
  lat: number;
  lon: number;
}

export interface CheckpointWeather {
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  temperature_f: number;
  weather_code: number;
  condition: string;
  forecast_time: string;
}

export interface CheckpointRisk {
  level: RiskLevel;
  score: number;
  label: string;
  wind_risk: RiskLevel;
  rain_risk: RiskLevel;
  snow_risk: RiskLevel;
  load_override_applied: boolean;
  reasons: string[];
}

export interface Checkpoint {
  index: number;
  mile_marker: number;
  segment_miles: number;
  lat: number;
  lon: number;
  elapsed_seconds: number;
  eta: string;
  weather: CheckpointWeather;
  risk: CheckpointRisk;
}

export interface RiskSummary {
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  moderate_miles: number;
  low_miles: number;
  average_risk_score: number;
  max_risk_level: RiskLevel;
  max_risk_label: string;
  has_no_travel: boolean;
  load_override_checkpoints: number;
  total_distance_miles: number;
}

export interface RouteOption {
  id: string;
  name: string;
  rank: number;
  recommended: boolean;
  recommendation_reason: string;
  distance_miles: number;
  duration_seconds: number;
  arrival_time: string;
  polyline: [number, number][];
  checkpoints: Checkpoint[];
  risk_summary: RiskSummary;
}

export interface CorridorBounds {
  min_lat: number;
  max_lat: number;
  min_lon: number;
  max_lon: number;
}

export interface RoutePlanResponse {
  origin: GeoPlace;
  destination: GeoPlace;
  departure_time: string;
  load_weight_lbs: number;
  interval_miles: 10 | 25 | 50;
  corridor_bounds: CorridorBounds;
  routes: RouteOption[];
}

export interface HeatmapGridPoint {
  lat: number;
  lon: number;
  wind: number[];
  rain: number[];
  snow: number[];
  risk: number[];
}

export interface HeatmapResponse {
  bounds: CorridorBounds;
  grid_rows: number;
  grid_cols: number;
  hours: number;
  frame_times: string[];
  points: HeatmapGridPoint[];
}

export interface TripPlanRequest {
  origin: string;
  destination: string;
  origin_lat?: number;
  origin_lon?: number;
  destination_lat?: number;
  destination_lon?: number;
  departure_time: string;
  load_weight_lbs: number;
  interval_miles: 10 | 25 | 50;
}

export const RISK_COLORS: Record<RiskLevel, string> = {
  low: "#10b981",
  moderate: "#f59e0b",
  high: "#f97316",
  severe: "#ef4444",
  no_travel: "#991b1b",
};

export const RISK_LABELS: Record<RiskLevel, string> = {
  low: "Low",
  moderate: "Moderate",
  high: "High",
  severe: "Severe",
  no_travel: "No Travel",
};

export function formatDuration(seconds: number): string {
  const totalMins = Math.round(seconds / 60);
  const hours = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  if (hours > 0) return `${hours}h ${mins}m`;
  return `${mins}m`;
}

export function formatEta(isoString: string): string {
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return isoString;
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}
