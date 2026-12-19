import React from "react";
import { AlertTriangle, CheckCircle2, Clock, MapPin, ShieldAlert } from "lucide-react";
import {
  formatDuration,
  formatEta,
  RISK_COLORS,
  RISK_LABELS,
  type RouteOption,
} from "../types";

interface RouteSummaryListProps {
  routes: RouteOption[];
  selectedRouteId: string | null;
  onSelectRoute: (routeId: string) => void;
}

export const RouteSummaryList: React.FC<RouteSummaryListProps> = ({
  routes,
  selectedRouteId,
  onSelectRoute,
}) => {
  if (!routes.length) return null;

  return (
    <div className="routes-list">
      <div className="section-header">
        <h3>Route Options ({routes.length})</h3>
        <span className="section-sub">Ranked by safety then time</span>
      </div>

      {routes.map((route) => {
        const rs = route.risk_summary;
        const isSelected = route.id === selectedRouteId;
        const total = Math.max(rs.total_distance_miles, 0.1);

        const segments = [
          { key: "no_travel", miles: rs.no_travel_miles, color: RISK_COLORS.no_travel, label: "No Travel" },
          { key: "severe", miles: rs.severe_miles, color: RISK_COLORS.severe, label: "Severe" },
          { key: "high", miles: rs.high_miles, color: RISK_COLORS.high, label: "High" },
          { key: "moderate", miles: rs.moderate_miles, color: RISK_COLORS.moderate, label: "Moderate" },
          { key: "low", miles: rs.low_miles, color: RISK_COLORS.low, label: "Low" },
        ];

        return (
          <div
            key={route.id}
            className={`route-card ${isSelected ? "selected" : ""} ${route.recommended ? "recommended" : ""}`}
            onClick={() => onSelectRoute(route.id)}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") onSelectRoute(route.id);
            }}
          >
            <div className="route-card-top">
              <div className="route-badges">
                <span className="rank-badge">#{route.rank}</span>
                {route.recommended && (
                  <span className="recommended-badge">
                    <CheckCircle2 size={12} /> Recommended
                  </span>
                )}
                {rs.has_no_travel && (
                  <span className="danger-badge">
                    <ShieldAlert size={12} /> No Travel
                  </span>
                )}
              </div>
              <span
                className="max-risk-pill"
                style={{
                  backgroundColor: `${RISK_COLORS[rs.max_risk_level]}22`,
                  color: RISK_COLORS[rs.max_risk_level],
                  borderColor: `${RISK_COLORS[rs.max_risk_level]}55`,
                }}
              >
                Max: {RISK_LABELS[rs.max_risk_level]}
              </span>
            </div>

            <div className="route-title">{route.name}</div>

            <div className="route-metrics">
              <span>
                <MapPin size={13} /> {route.distance_miles.toFixed(1)} mi
              </span>
              <span>
                <Clock size={13} /> {formatDuration(route.duration_seconds)}
              </span>
              <span>ETA: {formatEta(route.arrival_time)}</span>
            </div>

            <div className="risk-bar" title="Distance share by weather risk level">
              {segments.map((seg) =>
                seg.miles > 0 ? (
                  <div
                    key={seg.key}
                    style={{
                      width: `${(seg.miles / total) * 100}%`,
                      backgroundColor: seg.color,
                    }}
                    title={`${seg.label}: ${seg.miles} mi`}
                  />
                ) : null
              )}
            </div>

            <div className="risk-stats-grid">
              <div>
                <span className="stat-label">No Travel</span>
                <span className="stat-val" style={{ color: rs.no_travel_miles > 0 ? RISK_COLORS.no_travel : undefined }}>
                  {rs.no_travel_miles} mi
                </span>
              </div>
              <div>
                <span className="stat-label">Severe</span>
                <span className="stat-val" style={{ color: rs.severe_miles > 0 ? RISK_COLORS.severe : undefined }}>
                  {rs.severe_miles} mi
                </span>
              </div>
              <div>
                <span className="stat-label">High</span>
                <span className="stat-val" style={{ color: rs.high_miles > 0 ? RISK_COLORS.high : undefined }}>
                  {rs.high_miles} mi
                </span>
              </div>
              <div>
                <span className="stat-label">Avg Risk</span>
                <span className="stat-val">{rs.average_risk_score.toFixed(2)}</span>
              </div>
            </div>

            {rs.load_override_checkpoints > 0 && (
              <div className="load-override-note">
                <AlertTriangle size={12} /> Heavy-load rule escalated {rs.load_override_checkpoints} checkpoint(s)
              </div>
            )}

            <p className="route-reason">{route.recommendation_reason}</p>
          </div>
        );
      })}
    </div>
  );
};
