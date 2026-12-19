import React, { useEffect, useRef, useState } from "react";
import { Calendar, Compass, Navigation, Scale, Search, Sliders } from "lucide-react";
import { searchLocations } from "../api";
import type { GeoPlace, TripPlanRequest } from "../types";

interface TripFormProps {
  loading: boolean;
  onSubmit: (req: TripPlanRequest) => void;
}

const PRESET_CORRIDORS = [
  {
    label: "Chicago -> Denver",
    origin: "Chicago, IL",
    origin_lat: 41.8781,
    origin_lon: -87.6298,
    destination: "Denver, CO",
    destination_lat: 39.7392,
    destination_lon: -104.9903,
    load: 42000,
  },
  {
    label: "Dallas -> Atlanta",
    origin: "Dallas, TX",
    origin_lat: 32.7767,
    origin_lon: -96.797,
    destination: "Atlanta, GA",
    destination_lat: 33.749,
    destination_lon: -84.388,
    load: 35000,
  },
  {
    label: "Seattle -> Salt Lake City",
    origin: "Seattle, WA",
    origin_lat: 47.6062,
    origin_lon: -122.3321,
    destination: "Salt Lake City, UT",
    destination_lat: 40.7608,
    destination_lon: -111.891,
    load: 45000,
  },
];

function getDefaultLocalDateTime(): string {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  now.setHours(now.getHours() + 1);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

export const TripForm: React.FC<TripFormProps> = ({ loading, onSubmit }) => {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [originCoord, setOriginCoord] = useState<{ lat: number; lon: number } | null>({
    lat: 41.8781,
    lon: -87.6298,
  });
  const [destination, setDestination] = useState("Denver, CO");
  const [destCoord, setDestCoord] = useState<{ lat: number; lon: number } | null>({
    lat: 39.7392,
    lon: -104.9903,
  });
  const [departureLocal, setDepartureLocal] = useState(getDefaultLocalDateTime);
  const [loadWeight, setLoadWeight] = useState(42000);
  const [intervalMiles, setIntervalMiles] = useState<10 | 25 | 50>(25);

  const [originSuggestions, setOriginSuggestions] = useState<GeoPlace[]>([]);
  const [destSuggestions, setDestSuggestions] = useState<GeoPlace[]>([]);
  const [activeField, setActiveField] = useState<"origin" | "destination" | null>(null);

  const debounceRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, []);

  const triggerAutocomplete = (field: "origin" | "destination", value: string) => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    if (value.trim().length < 3) {
      if (field === "origin") setOriginSuggestions([]);
      else setDestSuggestions([]);
      return;
    }
    debounceRef.current = window.setTimeout(async () => {
      const results = await searchLocations(value);
      if (field === "origin") setOriginSuggestions(results);
      else setDestSuggestions(results);
    }, 320);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!origin.trim() || !destination.trim()) return;
    setActiveField(null);

    const depIso = new Date(departureLocal).toISOString();
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      ...(originCoord ? { origin_lat: originCoord.lat, origin_lon: originCoord.lon } : {}),
      ...(destCoord ? { destination_lat: destCoord.lat, destination_lon: destCoord.lon } : {}),
      departure_time: depIso,
      load_weight_lbs: Number(loadWeight) || 0,
      interval_miles: intervalMiles,
    });
  };

  const applyPreset = (preset: (typeof PRESET_CORRIDORS)[number]) => {
    setOrigin(preset.origin);
    setOriginCoord({ lat: preset.origin_lat, lon: preset.origin_lon });
    setDestination(preset.destination);
    setDestCoord({ lat: preset.destination_lat, lon: preset.destination_lon });
    setLoadWeight(preset.load);
    setActiveField(null);
  };

  return (
    <form className="trip-form" onSubmit={handleSubmit}>
      <div className="presets-row">
        <span className="presets-label">Quick corridors:</span>
        {PRESET_CORRIDORS.map((p) => (
          <button
            key={p.label}
            type="button"
            className="preset-chip"
            onClick={() => applyPreset(p)}
          >
            {p.label}
          </button>
        ))}
      </div>

      <div className="form-group autocomplete-wrap">
        <label htmlFor="origin-input">
          <Compass size={14} /> Origin
        </label>
        <input
          id="origin-input"
          type="text"
          value={origin}
          placeholder="City, state, or address"
          onFocus={() => setActiveField("origin")}
          onChange={(e) => {
            setOrigin(e.target.value);
            setOriginCoord(null);
            triggerAutocomplete("origin", e.target.value);
          }}
          required
        />
        {activeField === "origin" && originSuggestions.length > 0 && (
          <ul className="suggestions-list">
            {originSuggestions.map((item, idx) => (
              <li
                key={idx}
                onMouseDown={() => {
                  setOrigin(item.name);
                  setOriginCoord({ lat: item.lat, lon: item.lon });
                  setOriginSuggestions([]);
                  setActiveField(null);
                }}
              >
                {item.name}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="form-group autocomplete-wrap">
        <label htmlFor="dest-input">
          <Navigation size={14} /> Destination
        </label>
        <input
          id="dest-input"
          type="text"
          value={destination}
          placeholder="City, state, or address"
          onFocus={() => setActiveField("destination")}
          onChange={(e) => {
            setDestination(e.target.value);
            setDestCoord(null);
            triggerAutocomplete("destination", e.target.value);
          }}
          required
        />
        {activeField === "destination" && destSuggestions.length > 0 && (
          <ul className="suggestions-list">
            {destSuggestions.map((item, idx) => (
              <li
                key={idx}
                onMouseDown={() => {
                  setDestination(item.name);
                  setDestCoord({ lat: item.lat, lon: item.lon });
                  setDestSuggestions([]);
                  setActiveField(null);
                }}
              >
                {item.name}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="form-row-2">
        <div className="form-group">
          <label htmlFor="departure-input">
            <Calendar size={14} /> Departure
          </label>
          <input
            id="departure-input"
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => setDepartureLocal(e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="weight-input">
            <Scale size={14} /> Load Weight (lb)
          </label>
          <input
            id="weight-input"
            type="number"
            min={0}
            max={200000}
            step={1000}
            value={loadWeight}
            onChange={(e) => setLoadWeight(Number(e.target.value))}
            required
          />
        </div>
      </div>

      <div className="load-hint">
        {loadWeight > 40000
          ? "Heavy load (>40k lb): 35-44 mph wind upgraded to Severe; 45-54 mph upgraded to No Travel."
          : loadWeight > 30000
          ? "Medium-heavy load (>30k lb): 45-54 mph wind upgraded to No Travel."
          : "Standard load (<=30k lb): Base wind, rain, and snow thresholds apply."}
      </div>

      <div className="form-group">
        <label>
          <Sliders size={14} /> Weather Sampling Interval
        </label>
        <div className="interval-pills">
          {([10, 25, 50] as const).map((miles) => (
            <button
              key={miles}
              type="button"
              className={`interval-pill ${intervalMiles === miles ? "active" : ""}`}
              onClick={() => setIntervalMiles(miles)}
            >
              Every {miles} mi
            </button>
          ))}
        </div>
      </div>

      <button type="submit" className="submit-btn" disabled={loading}>
        <Search size={16} />
        {loading ? "Analyzing 3 Routes & Weather..." : "Analyze Safest Routes"}
      </button>
    </form>
  );
};
