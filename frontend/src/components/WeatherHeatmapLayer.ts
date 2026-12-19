import L from "leaflet";
import type { HeatmapMetric, HeatmapResponse } from "../types";

const OFFSCREEN_W = 120;
const OFFSCREEN_H = 96;

function colorRamp(t: number, metric: HeatmapMetric): [number, number, number, number] {
  const clamped = Math.max(0, Math.min(1, t));

  // For rain and snow, keep 0 precipitation fully transparent so the map stays crisp
  if ((metric === "rain" || metric === "snow") && clamped < 0.03) {
    return [0, 0, 0, 0];
  }

  // Color stops: Emerald -> Amber -> Orange -> Red -> Dark Crimson
  const stops: Array<[number, [number, number, number, number]]> =
    metric === "rain"
      ? [
          [0.0, [56, 189, 248, 0]],
          [0.12, [56, 189, 248, 95]],
          [0.35, [37, 99, 235, 145]],
          [0.65, [124, 58, 237, 185]],
          [1.0, [153, 27, 27, 220]],
        ]
      : metric === "snow"
      ? [
          [0.0, [186, 230, 253, 0]],
          [0.15, [125, 211, 252, 110]],
          [0.45, [99, 102, 241, 160]],
          [0.75, [168, 85, 247, 195]],
          [1.0, [153, 27, 27, 225]],
        ]
      : [
          [0.0, [16, 185, 129, 55]],
          [0.25, [245, 158, 11, 120]],
          [0.5, [249, 115, 22, 165]],
          [0.75, [239, 68, 68, 195]],
          [1.0, [153, 27, 27, 225]],
        ];

  for (let i = 0; i < stops.length - 1; i++) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (clamped >= t0 && clamped <= t1) {
      const f = (clamped - t0) / Math.max(t1 - t0, 1e-6);
      return [
        Math.round(c0[0] + (c1[0] - c0[0]) * f),
        Math.round(c0[1] + (c1[1] - c0[1]) * f),
        Math.round(c0[2] + (c1[2] - c0[2]) * f),
        Math.round(c0[3] + (c1[3] - c0[3]) * f),
      ];
    }
  }
  return stops[stops.length - 1][1];
}

function normalizeValue(val: number, metric: HeatmapMetric): number {
  switch (metric) {
    case "risk":
      return (val - 1) / 4;
    case "wind":
      return Math.min(1, val / 60);
    case "rain":
      return Math.min(1, val / 1.1);
    case "snow":
      return Math.min(1, val / 3.2);
  }
}

/**
 * Custom Leaflet Canvas layer that renders a bilinear-interpolated weather field
 * over the trip corridor at 60fps during 0-48 hour slider scrubbing and animation.
 */
export class WeatherHeatmapLayer extends L.Layer {
  private map: L.Map | null = null;
  private canvas: HTMLCanvasElement | null = null;
  private offscreen: HTMLCanvasElement;
  private offCtx: CanvasRenderingContext2D;
  private imageData: ImageData;

  private data: HeatmapResponse | null = null;
  private hourIndex = 0;
  private metric: HeatmapMetric = "risk";
  private visible = true;
  private opacity = 0.72;

  constructor() {
    super();
    this.offscreen = document.createElement("canvas");
    this.offscreen.width = OFFSCREEN_W;
    this.offscreen.height = OFFSCREEN_H;
    const ctx = this.offscreen.getContext("2d");
    if (!ctx) throw new Error("Unable to initialize 2D canvas context");
    this.offCtx = ctx;
    this.imageData = ctx.createImageData(OFFSCREEN_W, OFFSCREEN_H);
  }

  onAdd(map: L.Map): this {
    this.map = map;
    const canvas = L.DomUtil.create("canvas", "weather-heatmap-canvas") as HTMLCanvasElement;
    canvas.style.position = "absolute";
    canvas.style.pointerEvents = "none";
    canvas.style.zIndex = "350";
    this.canvas = canvas;

    const pane = map.getPane("overlayPane");
    if (pane) pane.appendChild(canvas);

    map.on("move zoom resize viewreset", this.projectToScreen, this);
    this.renderOffscreenField();
    this.projectToScreen();
    return this;
  }

  onRemove(map: L.Map): this {
    map.off("move zoom resize viewreset", this.projectToScreen, this);
    if (this.canvas && this.canvas.parentNode) {
      this.canvas.parentNode.removeChild(this.canvas);
    }
    this.canvas = null;
    this.map = null;
    return this;
  }

  setHeatmapData(data: HeatmapResponse | null): void {
    this.data = data;
    this.renderOffscreenField();
    this.projectToScreen();
  }

  setFrame(hourIndex: number, metric: HeatmapMetric, visible: boolean, opacity: number): void {
    const fieldChanged = this.hourIndex !== hourIndex || this.metric !== metric;
    this.hourIndex = hourIndex;
    this.metric = metric;
    this.visible = visible;
    this.opacity = opacity;
    if (fieldChanged) {
      this.renderOffscreenField();
    }
    this.projectToScreen();
  }

  private renderOffscreenField(): void {
    if (!this.data || !this.data.points.length) return;

    const { grid_rows: rows, grid_cols: cols, points } = this.data;
    const hIdx = Math.max(0, Math.min(this.data.hours, this.hourIndex));

    // Extract normalized grid values for the active hour and metric
    const grid = new Float32Array(rows * cols);
    for (let i = 0; i < points.length; i++) {
      const pt = points[i];
      const raw =
        this.metric === "risk"
          ? pt.risk[hIdx]
          : this.metric === "wind"
          ? pt.wind[hIdx]
          : this.metric === "rain"
          ? pt.rain[hIdx]
          : pt.snow[hIdx];
      grid[i] = normalizeValue(raw ?? 0, this.metric);
    }

    const buf = this.imageData.data;
    for (let py = 0; py < OFFSCREEN_H; py++) {
      // Canvas y=0 is max_lat (row = rows - 1), y=H-1 is min_lat (row = 0)
      const vNorm = 1 - py / (OFFSCREEN_H - 1);
      const rFloat = vNorm * (rows - 1);
      const r0 = Math.min(rows - 2, Math.max(0, Math.floor(rFloat)));
      const r1 = r0 + 1;
      const rf = rFloat - r0;

      // Soft vertical edge feathering (0..1)
      const edgeY = Math.min(1, Math.min(py / 10, (OFFSCREEN_H - 1 - py) / 10));

      for (let px = 0; px < OFFSCREEN_W; px++) {
        const uNorm = px / (OFFSCREEN_W - 1);
        const cFloat = uNorm * (cols - 1);
        const c0 = Math.min(cols - 2, Math.max(0, Math.floor(cFloat)));
        const c1 = c0 + 1;
        const cf = cFloat - c0;

        const v00 = grid[r0 * cols + c0];
        const v10 = grid[r0 * cols + c1];
        const v01 = grid[r1 * cols + c0];
        const v11 = grid[r1 * cols + c1];

        const top = v00 + (v10 - v00) * cf;
        const bot = v01 + (v11 - v01) * cf;
        const interp = top + (bot - top) * rf;

        const [r, g, b, a] = colorRamp(interp, this.metric);
        const edgeX = Math.min(1, Math.min(px / 10, (OFFSCREEN_W - 1 - px) / 10));
        const feather = Math.min(edgeX, edgeY);

        const idx = (py * OFFSCREEN_W + px) * 4;
        buf[idx] = r;
        buf[idx + 1] = g;
        buf[idx + 2] = b;
        buf[idx + 3] = Math.round(a * feather);
      }
    }

    this.offCtx.putImageData(this.imageData, 0, 0);
  }

  private projectToScreen = (): void => {
    if (!this.map || !this.canvas) return;
    const size = this.map.getSize();
    const topLeft = this.map.containerPointToLayerPoint([0, 0]);
    L.DomUtil.setPosition(this.canvas, topLeft);

    if (this.canvas.width !== size.x || this.canvas.height !== size.y) {
      this.canvas.width = size.x;
      this.canvas.height = size.y;
    }

    const ctx = this.canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);

    if (!this.visible || !this.data) return;

    const { bounds } = this.data;
    const nw = this.map.latLngToContainerPoint([bounds.max_lat, bounds.min_lon]);
    const se = this.map.latLngToContainerPoint([bounds.min_lat, bounds.max_lon]);

    const drawW = se.x - nw.x;
    const drawH = se.y - nw.y;
    if (drawW <= 0 || drawH <= 0) return;

    ctx.save();
    ctx.globalAlpha = this.opacity;
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(this.offscreen, nw.x, nw.y, drawW, drawH);
    ctx.restore();
  };
}
