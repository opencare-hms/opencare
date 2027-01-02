// SPDX-License-Identifier: AGPL-3.0-or-later
import { useMemo, useState } from "react";

const METRICS = [
  ["pulse", "Frequenza cardiaca", "#0f766e"],
  ["systolic_bp", "Pressione sistolica", "#b91c1c"],
  ["diastolic_bp", "Pressione diastolica", "#1d4ed8"],
  ["spo2", "SpO2", "#7c3aed"],
  ["temperature", "Temperatura", "#c2410c"],
  ["respiratory_rate", "Frequenza respiratoria", "#0e7490"],
  ["news2_score", "NEWS2", "#be123c"],
];

const RANGES = [
  ["hour", "Ultima ora", 60 * 60 * 1000],
  ["day", "Giorno", 24 * 60 * 60 * 1000],
  ["week", "Settimana", 7 * 24 * 60 * 60 * 1000],
];

function valueOf(row, metric) {
  if (metric === "news2_score") return row.news2_score ?? null;
  const raw = row.values?.[metric];
  return raw === null || raw === undefined || raw === "" ? null : Number(raw);
}

export default function VitalChart({ observations = [], title = "Andamento dei parametri" }) {
  const [metric, setMetric] = useState("pulse");
  const [range, setRange] = useState("day");

  const series = useMemo(() => {
    const windowMs = RANGES.find(([id]) => id === range)?.[2] ?? RANGES[1][2];
    const now = Date.now();
    return [...observations]
      .map((row) => ({
        at: new Date(row.measured_at).getTime(),
        value: valueOf(row, metric),
        label: row.measured_at,
      }))
      .filter((point) => point.value !== null && !Number.isNaN(point.value))
      .filter((point) => now - point.at <= windowMs)
      .sort((a, b) => a.at - b.at);
  }, [observations, metric, range]);

  const meta = METRICS.find(([id]) => id === metric) ?? METRICS[0];
  const values = series.map((point) => point.value);
  const min = values.length ? Math.min(...values) : 0;
  const max = values.length ? Math.max(...values) : 1;
  const span = max - min || 1;

  const width = 560;
  const height = 160;
  const padX = 36;
  const padY = 16;
  const usableW = width - padX * 2;
  const usableH = height - padY * 2;
  const coords = series.map((point, index) => {
    const x = series.length === 1 ? padX + usableW / 2 : padX + (index / (series.length - 1)) * usableW;
    const y = padY + usableH - ((point.value - min) / span) * usableH;
    return { ...point, x, y };
  });

  return (
    <div className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <div className="flex flex-wrap gap-2">
          <select className="field-input w-auto" value={metric} onChange={(event) => setMetric(event.target.value)}>
            {METRICS.map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
          <div className="flex overflow-hidden rounded-lg border border-slate-200">
            {RANGES.map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setRange(id)}
                className={`px-2.5 py-1.5 text-xs font-medium ${
                  range === id ? "bg-teal-600 text-white" : "bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {!coords.length ? (
        <p className="mt-4 rounded-lg bg-slate-50 px-3 py-6 text-center text-xs text-slate-500">
          Nessuna rilevazione per {meta[1]} nel periodo scelto.
        </p>
      ) : (
        <div className="mt-3 overflow-x-auto">
          <svg viewBox={`0 0 ${width} ${height}`} className="h-40 w-full min-w-[420px]" role="img" aria-label={meta[1]}>
            <line x1={padX} y1={padY} x2={padX} y2={height - padY} stroke="#e2e8f0" />
            <line x1={padX} y1={height - padY} x2={width - padX} y2={height - padY} stroke="#e2e8f0" />
            <text x={4} y={padY + 4} fontSize="10" fill="#64748b">
              {max.toFixed(1)}
            </text>
            <text x={4} y={height - padY} fontSize="10" fill="#64748b">
              {min.toFixed(1)}
            </text>
            {coords.length > 1 ? (
              <polyline
                fill="none"
                stroke={meta[2]}
                strokeWidth="2"
                points={coords.map((point) => `${point.x},${point.y}`).join(" ")}
              />
            ) : null}
            {coords.map((point, index) => (
              <g key={`${point.label}-${index}`}>
                <circle cx={point.x} cy={point.y} r="3" fill={meta[2]}>
                  <title>{`${new Date(point.label).toLocaleString("it-IT")} · ${meta[1]}: ${point.value}`}</title>
                </circle>
              </g>
            ))}
          </svg>
          <p className="mt-1 text-[11px] text-slate-500">
            {coords.length} rilevazioni · min {min} · max {max}
          </p>
        </div>
      )}
    </div>
  );
}
