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
    <div className="mb-2 border-b border-[#a0a0a0] pb-1.5 shadow-[0_1px_0_#fff]">
      {backTo ? (
        <Link
          to={backTo}
          className="mb-1 inline-flex items-center gap-1 text-[11px] font-bold text-[#0000cc] hover:underline"
        >
          <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2.4">
            <path d="M15 6l-6 6 6 6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          {backLabel}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          {eyebrow ? (
            <p className="text-[10px] font-bold uppercase tracking-wide text-[#1c4d96]">
              {eyebrow}
            </p>
          ) : null}
          <h1 className="text-[17px] font-bold leading-tight text-black">{title}</h1>
          {description ? (
            <p className="mt-0.5 max-w-3xl text-[11px] text-[#3b3a35]">{description}</p>
          ) : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-1.5">{actions}</div> : null}
      </div>
    </div>
  );
}

export function StatCard({ label, value, hint, tone = "default", icon }) {
  const tones = {
    default: "bg-[#fbfaf7] border-[#8c8c8c]",
    alert: "bg-[#fdeeee] border-[#a01414]",
    warning: "bg-[#fff8e1] border-[#a86f00]",
    success: "bg-[#eef6ee] border-[#1f6b1f]",
  };
  return (
    <div
      className={`border p-2 shadow-[inset_0_0_0_1px_#fff] ${
        tones[tone] ?? tones.default
      }`}
    >
      <div className="flex items-start justify-between gap-1">
        <p className="text-[10px] font-bold uppercase tracking-wide text-[#3b3a35]">
          {label}
        </p>
        {icon ? <span className="text-[#55534c] [&>svg]:h-4 [&>svg]:w-4">{icon}</span> : null}
      </div>
      <p className="mt-1 text-[19px] font-bold leading-none tabular-nums text-black">
        {value}
      </p>
      {hint ? <p className="mt-1 text-[10px] leading-snug text-[#3b3a35]">{hint}</p> : null}
    </div>
  );
}
