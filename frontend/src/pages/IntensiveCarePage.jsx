// SPDX-License-Identifier: AGPL-3.0-or-later
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import AdmissionFluidBalancePanel from "../components/AdmissionFluidBalancePanel.jsx";
import VitalChart from "../components/VitalChart.jsx";
import PageHeader from "../components/PageHeader.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

function ScorePanel({ admissionId }) {
  const [open, setOpen] = useState(false);
  const scores = useAsync(() => request(`/adt/admissions/${admissionId}/scores`), [admissionId]);
  const sofa = useMemo(
    () => (scores.data ?? []).filter((row) => row.kind === "SOFA").reverse(),
    [scores.data],
  );
  const max = Math.max(1, ...sofa.map((row) => row.total));

  return (
    <Card>
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Score SOFA</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Calcolo automatico dai valori clinici, con andamento.
          </p>
        </div>
        <Button variant="secondary" onClick={() => setOpen(true)}>
          Nuovo SOFA
        </Button>
      </div>
      {scores.error ? <ErrorAlert error={scores.error} className="m-3" /> : null}
      <div className="p-4">
        {sofa.length ? (
          <div className="space-y-2">
            {sofa.map((row) => (
              <div key={row.id} className="flex items-center gap-3 text-xs">
                <span className="w-28 shrink-0 text-slate-500">{formatDateTime(row.recorded_at)}</span>
                <div className="h-2.5 flex-1 overflow-hidden rounded bg-slate-100">
                  <div
                    className="h-full rounded bg-rose-500"
                    style={{ width: `${(row.total / max) * 100}%` }}
                  />
                </div>
                <span className="w-10 shrink-0 text-right font-semibold tabular-nums text-slate-800">
                  {row.total}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">Nessuno score SOFA registrato.</p>
        )}
        {sofa.length ? (
          <p className="mt-3 text-[11px] text-slate-500">
            Ultimo SOFA: {sofa[sofa.length - 1].total} ·{" "}
            {Object.entries(sofa[sofa.length - 1].components ?? {})
              .map(([key, value]) => `${humanize(key)} ${value}`)
              .join(" · ")}
          </p>
        ) : null}
      </div>

      <ActionDialog
        open={open}
        title="Score SOFA"
        description="Inserire i valori: il punteggio viene calcolato automaticamente."
        fields={[
          { name: "pao2_fio2", label: "PaO2/FiO2", type: "number", required: true },
          { name: "platelets", label: "Piastrine (10^3/µL)", type: "number", required: true },
          { name: "bilirubin", label: "Bilirubina (mg/dL)", type: "number", step: "0.1", required: true },
          { name: "map", label: "Pressione arteriosa media (mmHg)", type: "number", required: true },
          {
            name: "vasopressors",
            label: "Vasopressori",
            type: "select",
            defaultValue: "NONE",
            options: [
              { value: "NONE", label: "Nessuno" },
              { value: "LOW", label: "Dose bassa / dobutamina" },
              { value: "MEDIUM", label: "Dose media" },
              { value: "HIGH", label: "Dose alta" },
            ],
          },
          { name: "gcs", label: "Glasgow (GCS)", type: "number", required: true },
          { name: "creatinine", label: "Creatinina (mg/dL)", type: "number", step: "0.1", required: true },
          { name: "urine_output_ml", label: "Diuresi 24 h (ml)", type: "number" },
        ]}
        submitLabel="Calcola e registra"
        onClose={() => setOpen(false)}
        onSubmit={async (payload) => {
          const inputs = {
            pao2_fio2: payload.pao2_fio2,
            platelets: payload.platelets,
            bilirubin: payload.bilirubin,
            map: payload.map,
            vasopressors: payload.vasopressors ?? "NONE",
            gcs: payload.gcs,
            creatinine: payload.creatinine,
          };
          if (payload.urine_output_ml !== undefined) inputs.urine_output_ml = payload.urine_output_ml;
          await api.post(`/adt/admissions/${admissionId}/scores`, { kind: "SOFA", inputs });
          scores.reload();
        }}
      />
    </Card>
  );
}

export default function IntensiveCarePage() {
  const [selected, setSelected] = useState(null);
  const board = useAsync(() => request("/icu/board"), []);
  const observations = useAsync(
    () =>
      selected
        ? request(`/adt/admissions/${selected.admission_id}/observations?limit=200`).then((rows) =>
            Array.isArray(rows) ? rows : (rows?.items ?? []),
          )
        : Promise.resolve([]),
    [selected?.admission_id],
  );

  return (
    <div>
      <PageHeader
        title="Terapia intensiva"
        description="Posti letto, parametri monitorati con grafici, bilancio idrico e score SOFA."
      />

      {board.loading ? (
        <Card>
          <LoadingBlock label="Caricamento posti letto…" />
        </Card>
      ) : board.error ? (
        <Card className="p-4">
          <ErrorAlert error={board.error} />
        </Card>
      ) : (board.data ?? []).length ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {board.data.map((row) => {
            const values = row.latest_observation?.values ?? {};
            const active = selected?.admission_id === row.admission_id;
            return (
              <button
                key={row.admission_id}
                type="button"
                onClick={() => setSelected(row)}
                className={`rounded-xl border bg-white p-4 text-left shadow-sm transition ${
                  active ? "border-teal-500 ring-2 ring-teal-200" : "border-slate-200 hover:border-slate-300"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-900">{row.patient_name}</span>
                  <Badge tone="neutral">{row.bed_code ? `Letto ${row.bed_code}` : "Senza letto"}</Badge>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Cartella {row.chart_number} · {row.department_name}
                </p>
                <dl className="mt-2 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <dt className="text-slate-500">FC</dt>
                    <dd className="font-semibold">{values.pulse ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">PA</dt>
                    <dd className="font-semibold">
                      {values.systolic_bp ? `${values.systolic_bp}/${values.diastolic_bp ?? "—"}` : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">SpO2</dt>
                    <dd className="font-semibold">{values.spo2 ?? "—"}</dd>
                  </div>
                </dl>
                <p className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  {row.latest_observation ? (
                    <Badge tone={row.latest_observation.is_abnormal ? "danger" : "success"}>
                      NEWS2 {row.latest_observation.news2_score ?? "—"}
                    </Badge>
                  ) : null}
                  {row.latest_score ? (
                    <Badge tone="warning">
                      {row.latest_score.kind} {row.latest_score.total}
                    </Badge>
                  ) : null}
                  <span className="text-slate-500">
                    Bilancio oggi: {row.fluid_today.balance_ml >= 0 ? "+" : ""}
                    {row.fluid_today.balance_ml} ml
                  </span>
                </p>
              </button>
            );
          })}
        </div>
      ) : (
        <Card className="p-6 text-center text-sm text-slate-500">
          Nessun ricovero attivo in terapia intensiva.
        </Card>
      )}

      {selected ? (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              {selected.patient_name} · cartella {selected.chart_number}
            </h2>
            <Link
              to={`/ricoveri/${selected.admission_id}`}
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Apri cartella del ricovero
            </Link>
          </div>
          <Card>
            <VitalChart
              observations={observations.data ?? []}
              title="Monitoraggio parametri (ultima ora, giorno, settimana)"
            />
          </Card>
          <div className="grid gap-4 xl:grid-cols-2">
            <ScorePanel admissionId={selected.admission_id} />
            <AdmissionFluidBalancePanel admissionId={selected.admission_id} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
