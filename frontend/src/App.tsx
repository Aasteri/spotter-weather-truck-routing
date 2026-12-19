import React, { useEffect, useMemo, useState } from "react";
import { AlertCircle, ShieldCheck, Truck } from "lucide-react";
import { fetchCorridorHeatmap, planTripRoutes } from "./api";
import { CheckpointTable } from "./components/CheckpointTable";
import { HeatmapControls } from "./components/HeatmapControls";
import { RouteMap } from "./components/RouteMap";
import { RouteSummaryList } from "./components/RouteSummaryList";
import { TripForm } from "./components/TripForm";
import type {
  HeatmapMetric,
  HeatmapResponse,
  RoutePlanResponse,
  TripPlanRequest,
} from "./types";

export const App: React.FC = () => {
  const [plan, setPlan] = useState<RoutePlanResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [heatmap, setHeatmap] = useState<HeatmapResponse | null>(null);
  const [loadingHeatmap, setLoadingHeatmap] = useState(false);
  const [heatmapHour, setHeatmapHour] = useState(0);
  const [heatmapMetric, setHeatmapMetric] = useState<HeatmapMetric>("risk");
  const [heatmapVisible, setHeatmapVisible] = useState(true);
  const [heatmapOpacity, setHeatmapOpacity] = useState(0.72);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing || !heatmap) return;
    const id = window.setInterval(() => {
      setHeatmapHour((prev) => (prev >= heatmap.hours ? 0 : prev + 1));
    }, 260);
    return () => window.clearInterval(id);
  }, [playing, heatmap]);

  const handlePlanSubmit = async (req: TripPlanRequest) => {
    setLoadingPlan(true);
    setError(null);
    setPlaying(false);
    setHeatmapHour(0);

    try {
      const result = await planTripRoutes(req);
      setPlan(result);
      setSelectedRouteId(result.routes[0]?.id ?? null);

      setLoadingHeatmap(true);
      fetchCorridorHeatmap({
        bounds: result.corridor_bounds,
        departure_time: result.departure_time,
        load_weight_lbs: result.load_weight_lbs,
        hours: 48,
      })
        .then((hm) => setHeatmap(hm))
        .catch(() => setHeatmap(null))
        .finally(() => setLoadingHeatmap(false));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to plan routes");
    } finally {
      setLoadingPlan(false);
    }
  };

  const selectedRoute = useMemo(() => {
    if (!plan) return null;
    return plan.routes.find((r) => r.id === selectedRouteId) ?? plan.routes[0] ?? null;
  }, [plan, selectedRouteId]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <header className="brand-header">
          <div className="brand-icon">
            <Truck size={20} />
          </div>
          <div>
            <h1>Weather-Aware Truck Routing</h1>
            <p>ETA weather risk, heavy-load rules, and 48h corridor radar</p>
          </div>
        </header>

        <div className="sidebar-scroll">
          <TripForm loading={loadingPlan} onSubmit={handlePlanSubmit} />

          {error && (
            <div className="error-banner">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          {!plan && !loadingPlan && (
            <div className="empty-hint">
              <ShieldCheck size={20} />
              <div>
                <strong>Ready to analyze your trip</strong>
                <p>
                  Enter an origin, destination, departure time, and load weight (or click a quick
                  corridor) to compare 3 road routes with ETA-aligned weather risk.
                </p>
              </div>
            </div>
          )}

          {plan && (
            <RouteSummaryList
              routes={plan.routes}
              selectedRouteId={selectedRouteId}
              onSelectRoute={setSelectedRouteId}
            />
          )}
        </div>
      </aside>

      <main className="map-stage">
        <RouteMap
          origin={plan?.origin ?? null}
          destination={plan?.destination ?? null}
          routes={plan?.routes ?? []}
          selectedRouteId={selectedRouteId}
          onSelectRoute={setSelectedRouteId}
          heatmap={heatmap}
          heatmapHour={heatmapHour}
          heatmapMetric={heatmapMetric}
          heatmapVisible={heatmapVisible}
          heatmapOpacity={heatmapOpacity}
        />

        {(plan || heatmap) && (
          <div className="map-overlay-top">
            <HeatmapControls
              heatmap={heatmap}
              loading={loadingHeatmap}
              hourIndex={heatmapHour}
              onHourChange={(h) => {
                setPlaying(false);
                setHeatmapHour(h);
              }}
              playing={playing}
              onTogglePlay={() => setPlaying((p) => !p)}
              metric={heatmapMetric}
              onMetricChange={setHeatmapMetric}
              visible={heatmapVisible}
              onToggleVisible={() => setHeatmapVisible((v) => !v)}
              opacity={heatmapOpacity}
              onOpacityChange={setHeatmapOpacity}
            />
          </div>
        )}

        <CheckpointTable route={selectedRoute} />
      </main>
    </div>
  );
};

export default App;
