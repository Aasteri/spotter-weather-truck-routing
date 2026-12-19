import React from "react";
import { CloudRain, Eye, EyeOff, Flame, Pause, Play, Snowflake, Wind } from "lucide-react";
import { formatEta, type HeatmapMetric, type HeatmapResponse } from "../types";

interface HeatmapControlsProps {
  heatmap: HeatmapResponse | null;
  loading: boolean;
  hourIndex: number;
  onHourChange: (hour: number) => void;
  playing: boolean;
  onTogglePlay: () => void;
  metric: HeatmapMetric;
  onMetricChange: (metric: HeatmapMetric) => void;
  visible: boolean;
  onToggleVisible: () => void;
  opacity: number;
  onOpacityChange: (opacity: number) => void;
}

const METRICS: Array<{ id: HeatmapMetric; label: string; icon: React.ReactNode }> = [
  { id: "risk", label: "Risk", icon: <Flame size={13} /> },
  { id: "wind", label: "Wind", icon: <Wind size={13} /> },
  { id: "rain", label: "Rain", icon: <CloudRain size={13} /> },
  { id: "snow", label: "Snow", icon: <Snowflake size={13} /> },
];

export const HeatmapControls: React.FC<HeatmapControlsProps> = ({
  heatmap,
  loading,
  hourIndex,
  onHourChange,
  playing,
  onTogglePlay,
  metric,
  onMetricChange,
  visible,
  onToggleVisible,
  opacity,
  onOpacityChange,
}) => {
  const maxHours = heatmap?.hours ?? 48;
  const activeTime = heatmap?.frame_times?.[hourIndex];

  return (
    <div className="heatmap-bar">
      <div className="heatmap-top-row">
        <div className="heatmap-title-group">
          <button
            type="button"
            className="icon-toggle-btn"
            onClick={onToggleVisible}
            title={visible ? "Hide heatmap overlay" : "Show heatmap overlay"}
          >
            {visible ? <Eye size={15} /> : <EyeOff size={15} />}
          </button>
          <div>
            <div className="heatmap-title">
              Corridor Weather Heatmap (0-48h Forecast)
              {loading && <span className="loading-dot">Loading...</span>}
            </div>
            <div className="heatmap-timestamp">
              {activeTime
                ? `+${hourIndex}h from departure (${formatEta(activeTime)})`
                : `Forecast offset: +${hourIndex}h`}
            </div>
          </div>
        </div>

        <div className="metric-tabs">
          {METRICS.map((m) => (
            <button
              key={m.id}
              type="button"
              className={`metric-tab ${metric === m.id ? "active" : ""}`}
              onClick={() => onMetricChange(m.id)}
            >
              {m.icon}
              <span>{m.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="heatmap-slider-row">
        <button
          type="button"
          className="play-btn"
          onClick={onTogglePlay}
          disabled={!heatmap}
          title={playing ? "Pause forecast" : "Play 48-hour forecast"}
        >
          {playing ? <Pause size={14} /> : <Play size={14} />}
        </button>

        <input
          type="range"
          className="hour-slider"
          min={0}
          max={maxHours}
          step={1}
          value={hourIndex}
          disabled={!heatmap}
          onChange={(e) => onHourChange(Number(e.target.value))}
          aria-label="Forecast hour slider (0 to 48 hours)"
        />

        <span className="hour-readout">+{hourIndex}h</span>

        <label className="opacity-wrap" title="Heatmap opacity">
          <span>Opacity</span>
          <input
            type="range"
            min={0.2}
            max={0.95}
            step={0.05}
            value={opacity}
            onChange={(e) => onOpacityChange(Number(e.target.value))}
          />
        </label>
      </div>

      <div className="heatmap-legend">
        {metric === "rain" ? (
          <>
            <span>0 in/hr</span>
            <div className="legend-gradient rain" />
            <span>&gt;1.0 in/hr</span>
          </>
        ) : metric === "snow" ? (
          <>
            <span>0 in/hr</span>
            <div className="legend-gradient snow" />
            <span>&gt;3.0 in/hr</span>
          </>
        ) : metric === "wind" ? (
          <>
            <span>&lt;25 mph</span>
            <div className="legend-gradient risk" />
            <span>&gt;=55 mph</span>
          </>
        ) : (
          <>
            <span>Low</span>
            <div className="legend-gradient risk" />
            <span>Moderate</span>
            <span>High</span>
            <span>Severe</span>
            <span>No Travel</span>
          </>
        )}
      </div>
    </div>
  );
};
