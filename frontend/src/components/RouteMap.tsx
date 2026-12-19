import React, { useEffect, useRef } from "react";
import L from "leaflet";
import {
  formatDuration,
  formatEta,
  RISK_COLORS,
  type GeoPlace,
  type HeatmapMetric,
  type HeatmapResponse,
  type RouteOption,
} from "../types";
import { WeatherHeatmapLayer } from "./WeatherHeatmapLayer";

interface RouteMapProps {
  origin: GeoPlace | null;
  destination: GeoPlace | null;
  routes: RouteOption[];
  selectedRouteId: string | null;
  onSelectRoute: (routeId: string) => void;
  heatmap: HeatmapResponse | null;
  heatmapHour: number;
  heatmapMetric: HeatmapMetric;
  heatmapVisible: boolean;
  heatmapOpacity: number;
}

const ROUTE_PALETTE = ["#2563eb", "#7c3aed", "#0d9488"];

export const RouteMap: React.FC<RouteMapProps> = ({
  origin,
  destination,
  routes,
  selectedRouteId,
  onSelectRoute,
  heatmap,
  heatmapHour,
  heatmapMetric,
  heatmapVisible,
  heatmapOpacity,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const routesGroupRef = useRef<L.LayerGroup | null>(null);
  const checkpointsGroupRef = useRef<L.LayerGroup | null>(null);
  const heatmapLayerRef = useRef<WeatherHeatmapLayer | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [39.8283, -98.5795],
      zoom: 5,
      zoomControl: true,
      preferCanvas: true,
    });

    L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap contributors &copy; CARTO",
      maxZoom: 18,
    }).addTo(map);

    const heatLayer = new WeatherHeatmapLayer();
    heatLayer.addTo(map);

    const routesGroup = L.layerGroup().addTo(map);
    const checkpointsGroup = L.layerGroup().addTo(map);

    mapRef.current = map;
    routesGroupRef.current = routesGroup;
    checkpointsGroupRef.current = checkpointsGroup;
    heatmapLayerRef.current = heatLayer;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    heatmapLayerRef.current?.setHeatmapData(heatmap);
  }, [heatmap]);

  useEffect(() => {
    heatmapLayerRef.current?.setFrame(
      heatmapHour,
      heatmapMetric,
      heatmapVisible,
      heatmapOpacity
    );
  }, [heatmapHour, heatmapMetric, heatmapVisible, heatmapOpacity]);

  useEffect(() => {
    const map = mapRef.current;
    const routesGroup = routesGroupRef.current;
    const checkpointsGroup = checkpointsGroupRef.current;
    if (!map || !routesGroup || !checkpointsGroup) return;

    routesGroup.clearLayers();
    checkpointsGroup.clearLayers();

    if (!routes.length) return;

    const allBounds = L.latLngBounds([]);

    const orderedRoutes = [...routes].sort((a, b) => {
      if (a.id === selectedRouteId) return 1;
      if (b.id === selectedRouteId) return -1;
      return b.rank - a.rank;
    });

    orderedRoutes.forEach((route) => {
      const isSelected = route.id === selectedRouteId;
      const baseColor = ROUTE_PALETTE[(route.rank - 1) % ROUTE_PALETTE.length];

      if (isSelected) {
        L.polyline(route.polyline, {
          color: "#ffffff",
          weight: 9,
          opacity: 0.9,
          interactive: false,
        }).addTo(routesGroup);
      }

      const line = L.polyline(route.polyline, {
        color: isSelected ? baseColor : "#64748b",
        weight: isSelected ? 5 : 3.5,
        opacity: isSelected ? 0.95 : 0.65,
        dashArray: isSelected ? undefined : "6 6",
      }).addTo(routesGroup);

      line.bindTooltip(
        `<strong>#${route.rank} ${route.name}</strong><br/>${route.distance_miles} mi | ${formatDuration(route.duration_seconds)} | Avg Risk ${route.risk_summary.average_risk_score.toFixed(2)}`,
        { sticky: true }
      );
      line.on("click", () => onSelectRoute(route.id));

      route.polyline.forEach((pt) => allBounds.extend(pt));
    });

    routes.forEach((route) => {
      const isSelected = route.id === selectedRouteId;
      route.checkpoints.forEach((cp) => {
        const color = RISK_COLORS[cp.risk.level];
        const marker = L.circleMarker([cp.lat, cp.lon], {
          radius: isSelected ? (cp.risk.score >= 4 ? 8 : 6) : 3.5,
          fillColor: color,
          color: "#ffffff",
          weight: isSelected ? 2 : 1,
          fillOpacity: isSelected ? 0.95 : 0.45,
        }).addTo(checkpointsGroup);

        const popupHtml = `
          <div class="cp-popup">
            <div class="cp-popup-head">
              <strong>Mile ${cp.mile_marker.toFixed(0)}</strong>
              <span class="cp-popup-badge" style="background:${color};color:#fff">${cp.risk.label}</span>
            </div>
            <div class="cp-popup-route">${route.name}</div>
            <div class="cp-popup-eta"><strong>ETA:</strong> ${formatEta(cp.eta)}</div>
            <div class="cp-popup-grid">
              <div><span>Wind:</span> ${cp.weather.wind_mph.toFixed(1)} mph</div>
              <div><span>Rain:</span> ${cp.weather.rain_in_hr.toFixed(2)} in/hr</div>
              <div><span>Snow:</span> ${cp.weather.snow_in_hr.toFixed(2)} in/hr</div>
              <div><span>Temp:</span> ${cp.weather.temperature_f.toFixed(0)} F</div>
            </div>
            <div class="cp-popup-cond">${cp.weather.condition}</div>
            <div class="cp-popup-reasons">${cp.risk.reasons.join("<br/>")}</div>
          </div>
        `;
        marker.bindPopup(popupHtml, { maxWidth: 280 });
      });
    });

    if (origin) {
      L.circleMarker([origin.lat, origin.lon], {
        radius: 9,
        fillColor: "#0f172a",
        color: "#ffffff",
        weight: 3,
        fillOpacity: 1,
      })
        .bindTooltip(`Origin: ${origin.name}`, { direction: "top" })
        .addTo(checkpointsGroup);
    }

    if (destination) {
      L.circleMarker([destination.lat, destination.lon], {
        radius: 9,
        fillColor: "#2563eb",
        color: "#ffffff",
        weight: 3,
        fillOpacity: 1,
      })
        .bindTooltip(`Destination: ${destination.name}`, { direction: "top" })
        .addTo(checkpointsGroup);
    }

    if (allBounds.isValid()) {
      map.fitBounds(allBounds, { padding: [48, 48] });
    }
  }, [routes, selectedRouteId, origin, destination, onSelectRoute]);

  return <div ref={containerRef} className="map-container" />;
};
