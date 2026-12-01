// SPDX-License-Identifier: AGPL-3.0-or-later
import { describeError } from "../lib/api.js";

const TONES = {
  error: "border-[#a01414] bg-[#fdeeee] text-[#6e0c0c]",
  warning: "border-[#a86f00] bg-[#fff8e1] text-[#4a2f00]",
  info: "border-[#0f4b8c] bg-[#eef4fb] text-[#082d57]",
  success: "border-[#1f6b1f] bg-[#eef6ee] text-[#104310]",
};

const BADGES = {
  neutral: "border-[#a0a0a0] bg-[#e4e1d7] text-black",
  teal: "border-[#1c4d96] bg-[#dbe4f1] text-[#0a246a]",
  success: "border-[#1f6b1f] bg-[#d7ebd7] text-[#155415]",
  warning: "border-[#a86f00] bg-[#ffefb8] text-[#664100]",
  danger: "border-[#a01414] bg-[#f9d6d6] text-[#6e0c0c]",
};

export function Card({ className = "", children }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function CardHeader({ title, description, action }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2 border-b border-[#a0a0a0] bg-[#e4e1d7] px-2.5 py-1.5">
      <div>
        <h2 className="text-[11px] font-bold uppercase tracking-wide text-black">
          {title}
        </h2>
        {description ? (
          <p className="mt-0.5 text-[11px] text-[#3b3a35]">{description}</p>
        ) : null}
      </div>
      {action}
    </div>
  );
}

export function Button({
  variant = "primary",
  className = "",
  type = "button",
  children,
  ...props
}) {
  const variantClass =
    variant === "secondary" ? "btn-secondary" : variant === "ghost"
      ? "border-transparent bg-transparent hover:bg-[#dbe4f1]"
      : "btn-primary";
  return (
    <button type={type} className={`btn ${variantClass} ${className}`} {...props}>
      {children}
    </button>
  );
}

export function Alert({ tone = "error", title, children, className = "" }) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`border px-2.5 py-2 text-[11px] ${
        TONES[tone] ?? TONES.info
      } ${className}`}
    >
      {title ? <p className="font-bold">{title}</p> : null}
      {children ? <div className={title ? "mt-1" : ""}>{children}</div> : null}
    </div>
  );
}

export function ErrorAlert({ error, className = "" }) {
  if (!error) return null;
  return (
    <Alert tone="error" className={className}>
      <span>{describeError(error)}</span>
      {error.requestId ? (
        <span className="mt-1 block text-[10px] opacity-70">
          Richiesta {error.requestId}
        </span>
      ) : null}
    </Alert>
  );
}

export function Badge({ tone = "neutral", children }) {
  return (
    <span
      className={`inline-flex items-center border px-1 py-[1px] text-[10px] font-bold uppercase tracking-wide ${
        BADGES[tone] ?? BADGES.neutral
      }`}
    >
      {children}
    </span>
  );
}

export function Spinner({ className = "h-5 w-5" }) {
  return (
    <svg
      className={`animate-spin text-[#0a246a] ${className}`}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.2" strokeWidth="4" />
      <path
        d="M21 12a9 9 0 0 0-9-9"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinecap="butt"
      />
    </svg>
  );
}

export function LoadingBlock({ label = "Caricamento in corso…" }) {
  return (
    <div className="flex items-center gap-2 px-2.5 py-6 text-[11px] text-[#2a2926]">
      <Spinner className="h-4 w-4" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({ title, description }) {
  return (
    <div className="px-2.5 py-6 text-center">
      <p className="text-[12px] font-bold text-[#2a2926]">{title}</p>
      {description ? (
        <p className="mt-1 text-[11px] text-[#55534c]">{description}</p>
      ) : null}
    </div>
  );
}

export function Field({ label, htmlFor, hint, children }) {
  return (
    <div>
      <label className="field-label" htmlFor={htmlFor}>
        {label}
      </label>
      {children}
      {hint ? <p className="mt-0.5 text-[10px] text-[#55534c]">{hint}</p> : null}
    </div>
  );
}
