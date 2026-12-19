import React, { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { formatEta, RISK_COLORS, type RouteOption } from "../types";

interface CheckpointTableProps {
  route: RouteOption | null;
}

export const CheckpointTable: React.FC<CheckpointTableProps> = ({ route }) => {
  const [expanded, setExpanded] = useState(false);

  if (!route) return null;

  return (
    <div className={`checkpoint-drawer ${expanded ? "open" : ""}`}>
      <button
        type="button"
        className="drawer-toggle"
        onClick={() => setExpanded((prev) => !prev)}
      >
        <span>
          Checkpoints for <strong>{route.name}</strong> ({route.checkpoints.length} sampled points)
        </span>
        {expanded ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
      </button>

      {expanded && (
        <div className="drawer-table-wrap">
          <table className="cp-table">
            <thead>
              <tr>
                <th>Mile</th>
                <th>ETA</th>
                <th>Risk</th>
                <th>Wind (mph)</th>
                <th>Rain (in/hr)</th>
                <th>Snow (in/hr)</th>
                <th>Temp</th>
                <th>Condition & Rules</th>
              </tr>
            </thead>
            <tbody>
              {route.checkpoints.map((cp) => (
                <tr key={cp.index}>
                  <td>{cp.mile_marker.toFixed(0)} mi</td>
                  <td>{formatEta(cp.eta)}</td>
                  <td>
                    <span
                      className="risk-pill"
                      style={{
                        backgroundColor: `${RISK_COLORS[cp.risk.level]}22`,
                        color: RISK_COLORS[cp.risk.level],
                      }}
                    >
                      {cp.risk.label}
                    </span>
                  </td>
                  <td>{cp.weather.wind_mph.toFixed(1)}</td>
                  <td>{cp.weather.rain_in_hr.toFixed(2)}</td>
                  <td>{cp.weather.snow_in_hr.toFixed(2)}</td>
                  <td>{cp.weather.temperature_f.toFixed(0)} F</td>
                  <td className="reasons-cell">
                    {cp.weather.condition}. {cp.risk.reasons.join("; ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
