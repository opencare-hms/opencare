// SPDX-License-Identifier: AGPL-3.0-or-later
import { Badge, Card, ErrorAlert, LoadingBlock } from "./ui.jsx";
import { request } from "../lib/api.js";
import { useAsync } from "../lib/useList.js";

const CATEGORIES = [
  ["required", "Moduli richiesti"],
  ["recommended", "Moduli consigliati"],
  ["sdo", "Coerenza SDO"],
];

export default function AdmissionQualityPanel({ admissionId }) {
  const quality = useAsync(
    () => request(`/adt/admissions/${admissionId}/quality`),
    [admissionId],
  );
  const suggestions = useAsync(
    () => request(`/adt/admissions/${admissionId}/discharge-suggestions`),
    [admissionId],
  );

  if (quality.loading) {
    return (
      <Card className="p-4">
        <LoadingBlock label="Verifica qualità in corso…" />
      </Card>
    );
  }
  if (quality.error) {
    return (
      <Card className="p-4">
        <ErrorAlert error={quality.error} />
      </Card>
    );
  }
  const data = quality.data;
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      {CATEGORIES.map(([category, title]) => {
        const checks = (data?.checks ?? []).filter((item) => item.category === category);
        const okCount = checks.filter((item) => item.ok).length;
        return (
          <Card key={category} className="p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
              <Badge tone={okCount === checks.length ? "success" : "warning"}>
                {okCount}/{checks.length}
              </Badge>
            </div>
            <ul className="mt-3 space-y-1.5 text-[13px]">
              {checks.map((item) => (
                <li key={item.code} className="flex items-start gap-2">
                  <span
                    className={`mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                      item.ok ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {item.ok ? "✓" : "!"}
                  </span>
                  <span className="min-w-0">
                    <span className={item.ok ? "text-slate-700" : "font-medium text-slate-900"}>
                      {item.label}
                    </span>
                    {item.detail ? (
                      <span className="block text-[11px] text-slate-500">{item.detail}</span>
                    ) : null}
                  </span>
                </li>
              ))}
              {!checks.length ? (
                <li className="text-xs text-slate-500">Nessun controllo per questa categoria.</li>
              ) : null}
            </ul>
          </Card>
        );
      })}

      <Card className="p-4 xl:col-span-3">
        <h2 className="text-sm font-semibold text-slate-900">
          Acquisizione automatica dalle schede
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Dati proposti per la dimissione a partire da diagnosi, diario e prestazioni del ricovero.
        </p>
        {suggestions.error ? <ErrorAlert error={suggestions.error} className="mt-3" /> : null}
        <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-[11px] uppercase text-slate-500">Diagnosi di dimissione</dt>
            <dd>{suggestions.data?.discharge_diagnosis ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase text-slate-500">Codice ICD-10</dt>
            <dd>{suggestions.data?.icd10_discharge ?? "—"}</dd>
          </div>
          <div>
            <dt className="text-[11px] uppercase text-slate-500">Fonti</dt>
            <dd className="text-xs text-slate-600">
              {suggestions.data
                ? `${suggestions.data.source.diagnoses} diagnosi · ${suggestions.data.source.notes} note · ${suggestions.data.source.procedures} prestazioni`
                : "—"}
            </dd>
          </div>
          <div className="sm:col-span-3">
            <dt className="text-[11px] uppercase text-slate-500">Note proposte</dt>
            <dd className="whitespace-pre-wrap text-slate-700">{suggestions.data?.notes || "—"}</dd>
          </div>
        </dl>
        <p className="mt-3 text-xs text-slate-500">
          I suggerimenti vengono compilati automaticamente quando si apre la finestra «Dimetti».
        </p>
      </Card>
    </div>
  );
}
