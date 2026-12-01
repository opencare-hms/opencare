// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect } from "react";
import { createPortal } from "react-dom";

const SIZES = {
  sm: "max-w-md",
  md: "max-w-lg",
  lg: "max-w-2xl",
  xl: "max-w-4xl",
};

/** Finestra di dialogo classica: barra del titolo blu, corpo grigio, piede a rilievo. */
export default function Modal({
  open,
  title,
  description,
  onClose,
  children,
  footer,
  size = "md",
}) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") onClose?.();
    };
    document.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-3">
      <button
        type="button"
        aria-label="Chiudi"
        className="absolute inset-0 cursor-default"
        onClick={onClose}
        tabIndex={-1}
      />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`retro-window relative flex max-h-[92vh] w-full ${SIZES[size]} flex-col`}
      >
        <div className="retro-titlebar flex items-center justify-between gap-3 px-1.5 py-[3px]">
          <h2 className="truncate text-[12px] font-bold">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            className="win-button bg-[#c0392b] text-white"
            aria-label="Chiudi"
          >
            ×
          </button>
        </div>

        {description ? (
          <p className="border-b border-[#c9c5b9] bg-[#f4f2ec] px-2.5 py-1.5 text-[11px] text-[#2a2926]">
            {description}
          </p>
        ) : null}

        <div className="flex-1 overflow-y-auto bg-[#fbfaf7] px-2.5 py-2.5 text-[12px]">
          {children}
        </div>

        {footer ? (
          <div className="flex flex-wrap items-center justify-end gap-1.5 border-t border-[#a0a0a0] bg-[#ece9d8] px-2.5 py-2 shadow-[inset_0_1px_0_#fff]">
            {footer}
          </div>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
