// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import { formatDate } from "../lib/format.js";
import { useDebounced, useList } from "../lib/useList.js";
import { IconSearch } from "./icons.jsx";

/**
 * Casella di ricerca paziente: mostra i risultati mentre si digita e
 * restituisce il paziente scelto tramite `onSelect`. Se `selected` è
 * valorizzato mostra la scheda compatta con il pulsante per cambiare.
 */
export default function PatientSearchInput({ selected, onSelect, label = "Paziente" }) {
  const [term, setTerm] = useState("");
  const query = useDebounced(term.trim(), 300);
  const enabled = query.length >= 2 && !selected;
  const { items, loading } = useList("/patients", {
    query,
    limit: 8,
    enabled,
  });

  useEffect(() => {
    if (selected) setTerm("");
  }, [selected]);

  if (selected) {
    return (
      <div>
        <span className="field-label">{label}</span>
        <div className="flex items-center justify-between gap-3 rounded-lg border border-teal-200 bg-teal-50/60 px-3 py-2">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-slate-900">
              {selected.last_name} {selected.first_name}
            </p>
            <p className="text-xs text-slate-600">
              Cartella {selected.chart_number} · {formatDate(selected.birth_date)} ·{" "}
              {selected.sex ?? "—"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onSelect(null)}
            className="text-xs font-semibold text-teal-700 hover:underline"
          >
            Cambia
          </button>
        </div>
      </div>
    );
  }

  return (
    <div>
      <label className="field-label" htmlFor="patient-search">
        {label}
      </label>
      <div className="relative">
        <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          id="patient-search"
          type="text"
          value={term}
          onChange={(event) => setTerm(event.target.value)}
          placeholder="Cognome, nome o numero di cartella…"
          className="field-input pl-9"
          autoComplete="off"
        />
      </div>

      {term.trim().length >= 2 ? (
        <div className="mt-1 max-h-56 overflow-y-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          {items.length ? (
            items.map((patient) => (
              <button
                key={patient.id}
                type="button"
                onClick={() => onSelect(patient)}
                className="flex w-full items-center justify-between gap-3 border-b border-slate-100 px-3 py-2 text-left last:border-b-0 hover:bg-slate-50"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-slate-900">
                    {patient.last_name} {patient.first_name}
                  </span>
                  <span className="block text-xs text-slate-500">
                    Cartella {patient.chart_number} · {formatDate(patient.birth_date)} ·{" "}
                    {patient.sex ?? "—"}
                  </span>
                </span>
                {patient.is_provisional ? (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                    PROVVISORIO
                  </span>
                ) : null}
              </button>
            ))
          ) : (
            <p className="px-3 py-3 text-sm text-slate-500">
              {loading ? "Ricerca in corso…" : "Nessun paziente trovato."}
            </p>
          )}
        </div>
      ) : null}
    </div>
  );
}
