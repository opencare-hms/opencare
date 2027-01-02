// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import { describeError, executeOperation } from "../lib/api.js";
import { Alert } from "./ui.jsx";

/** Anteprima della prima immagine di uno studio Orthanc, per il dialogo di refertazione. */
export default function StudyPreview({ orthancId }) {
  const [state, setState] = useState({ loading: true, url: null, error: null });

  useEffect(() => {
    if (!orthancId) return undefined;
    let cancelled = false;
    let objectUrl = null;
    setState({ loading: true, url: null, error: null });
    executeOperation({
      method: "GET",
      path: `/radiology/orthanc/studies/${encodeURIComponent(orthancId)}/preview`,
    })
      .then((result) => {
        if (cancelled) return;
        if (!result.blob) throw new Error("Anteprima non disponibile per questo studio.");
        objectUrl = URL.createObjectURL(result.blob);
        setState({ loading: false, url: objectUrl, error: null });
      })
      .catch((caught) => {
        if (!cancelled) setState({ loading: false, url: null, error: caught });
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [orthancId]);

  if (!orthancId) return null;

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2">
      <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        Immagine da Orthanc
      </p>
      {state.loading ? (
        <p className="py-6 text-center text-xs text-slate-500">Caricamento anteprima…</p>
      ) : null}
      {state.error ? <Alert tone="error">{describeError(state.error)}</Alert> : null}
      {state.url ? (
        <img
          src={state.url}
          alt="Anteprima dello studio Orthanc"
          className="mx-auto max-h-72 rounded object-contain"
        />
      ) : null}
    </div>
  );
}
