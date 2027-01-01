// SPDX-License-Identifier: AGPL-3.0-or-later
import { Link } from "react-router-dom";

export default function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  backTo,
  backLabel = "Indietro",
}) {
  return (
    <div className="mb-5">
      {backTo ? (
        <Link
          to={backTo}
          className="mb-2 inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
        >
          <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M15 6l-6 6 6 6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          {backLabel}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          {eyebrow ? (
            <p className="text-[11px] font-semibold uppercase tracking-wider text-teal-700">
              {eyebrow}
            </p>
          ) : null}
          <h1 className="text-xl font-semibold leading-tight text-slate-900">{title}</h1>
          {description ? (
            <p className="mt-1 max-w-3xl text-[13px] text-slate-500">{description}</p>
          ) : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </div>
  );
}

export function StatCard({ label, value, hint, tone = "default", icon }) {
  const tones = {
    default: "bg-white border-slate-200",
    alert: "bg-rose-50 border-rose-200",
    warning: "bg-amber-50 border-amber-200",
    success: "bg-emerald-50 border-emerald-200",
  };
  return (
    <div
      className={`rounded-xl border p-4 shadow-sm ${
        tones[tone] ?? tones.default
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium text-slate-500">{label}</p>
        {icon ? <span className="text-slate-400 [&>svg]:h-4 [&>svg]:w-4">{icon}</span> : null}
      </div>
      <p className="mt-2 text-2xl font-semibold leading-none tabular-nums text-slate-900">
        {value}
      </p>
      {hint ? <p className="mt-1.5 text-[11px] leading-snug text-slate-500">{hint}</p> : null}
    </div>
  );
}
