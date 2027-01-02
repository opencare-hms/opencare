// SPDX-License-Identifier: AGPL-3.0-or-later
import { useMemo, useState } from "react";

import ActionDialog from "./ActionDialog.jsx";
import { Badge, Button, Card, ErrorAlert } from "./ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

const COUNT_KINDS = [
  { value: "INSTRUMENT", label: "Feri / strumenti" },
  { value: "SPONGE", label: "Garze" },
  { value: "NEEDLE", label: "Aghi" },
];

function ObservationRow({ values }) {
  const entries = Object.entries(values ?? {}).filter(
    ([, value]) => value !== null && value !== undefined && value !== "",
  );
  if (!entries.length) return <span className="text-slate-500">—</span>;
  return (
    <span className="flex flex-wrap gap-1.5">
      {entries.map(([key, value]) => (
        <span key={key} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-700">
          {humanize(key)}: <span className="font-semibold">{String(value)}</span>
        </span>
      ))}
    </span>
  );
}

export default function SurgeryExtendedPanel({ procedureId, canRecord }) {
  const [dialog, setDialog] = useState(null);
  const base = `/surgery/procedures/${procedureId}`;

  const observations = useAsync(() => request(`${base}/observations`), [procedureId]);
  const medications = useAsync(() => request(`${base}/medications`), [procedureId]);
  const fluids = useAsync(() => request(`${base}/fluids`), [procedureId]);
  const materials = useAsync(() => request(`${base}/materials`), [procedureId]);
  const counts = useAsync(() => request(`${base}/item-counts`), [procedureId]);
  const stock = useAsync(() => request("/pharmacy/stock").catch(() => ({ rows: [] })), [procedureId]);

  const stockOptions = useMemo(() => {
    const seen = new Map();
    for (const row of stock.data?.rows ?? []) {
      if (!seen.has(row.item_id)) {
        seen.set(row.item_id, `${row.name} (${row.code}) · disp. ${row.quantity} ${row.unit ?? ""}`.trim());
      }
    }
    return [...seen.entries()].map(([value, label]) => ({ value, label }));
  }, [stock.data]);

  const refreshAll = () => {
    observations.reload();
    medications.reload();
    fluids.reload();
    materials.reload();
    counts.reload();
  };

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
          <h3 className="text-sm font-semibold text-slate-900">Parametri intraoperatori</h3>
          {canRecord ? (
            <Button variant="secondary" onClick={() => setDialog("observation")}>
              Registra parametri
            </Button>
          ) : null}
        </div>
        {observations.error ? <ErrorAlert error={observations.error} className="m-3" /> : null}
        <ul className="divide-y divide-slate-100 text-sm">
          {(observations.data ?? []).map((row) => (
            <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2">
              <ObservationRow values={row.values} />
              <span className="flex items-center gap-2 text-xs text-slate-500">
                {row.news2_score !== null && row.news2_score !== undefined ? (
                  <Badge tone="neutral">NEWS2 {row.news2_score}</Badge>
                ) : null}
                {formatDateTime(row.measured_at)}
              </span>
            </li>
          ))}
          {!observations.loading && !(observations.data ?? []).length ? (
            <li className="px-4 py-4 text-center text-xs text-slate-500">Nessun parametro registrato.</li>
          ) : null}
        </ul>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <h3 className="text-sm font-semibold text-slate-900">Farmaci intraoperatori</h3>
            {canRecord ? (
              <Button variant="secondary" onClick={() => setDialog("medication")}>
                Aggiungi
              </Button>
            ) : null}
          </div>
          {medications.error ? <ErrorAlert error={medications.error} className="m-3" /> : null}
          <ul className="divide-y divide-slate-100 text-sm">
            {(medications.data ?? []).map((row) => (
              <li key={row.id} className="flex items-center justify-between gap-2 px-4 py-2">
                <span>
                  <span className="font-medium text-slate-800">{row.drug_name}</span>{" "}
                  <span className="text-slate-600">
                    {row.dose} · {row.route}
                  </span>
                </span>
                <span className="text-xs text-slate-500">{formatDateTime(row.administered_at)}</span>
              </li>
            ))}
            {!(medications.data ?? []).length ? (
              <li className="px-4 py-4 text-center text-xs text-slate-500">Nessun farmaco registrato.</li>
            ) : null}
          </ul>
        </Card>

        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Fluidi intraoperatori</h3>
              <p className="text-[11px] text-slate-500">
                Entrate {fluids.data?.totals?.intake_ml ?? 0} ml · uscite{" "}
                {fluids.data?.totals?.output_ml ?? 0} ml · bilancio{" "}
                {fluids.data?.totals?.balance_ml ?? 0} ml
              </p>
            </div>
            {canRecord ? (
              <Button variant="secondary" onClick={() => setDialog("fluid")}>
                Aggiungi
              </Button>
            ) : null}
          </div>
          {fluids.error ? <ErrorAlert error={fluids.error} className="m-3" /> : null}
          <ul className="divide-y divide-slate-100 text-sm">
            {(fluids.data?.entries ?? []).map((row) => (
              <li key={row.id} className="flex items-center justify-between gap-2 px-4 py-2">
                <span>
                  <span className="text-emerald-700">+{row.intake_ml} ml</span> ·{" "}
                  <span className="text-amber-700">-{row.output_ml} ml</span>
                  {row.notes ? <span className="text-slate-500"> · {row.notes}</span> : null}
                </span>
                <span className="text-xs text-slate-500">{formatDateTime(row.recorded_at)}</span>
              </li>
            ))}
            {!(fluids.data?.entries ?? []).length ? (
              <li className="px-4 py-4 text-center text-xs text-slate-500">Nessun fluido registrato.</li>
            ) : null}
          </ul>
        </Card>

        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Materiali da magazzino</h3>
              <p className="text-[11px] text-slate-500">Scarico automatico dal magazzino sul paziente.</p>
            </div>
            {canRecord ? (
              <Button variant="secondary" onClick={() => setDialog("material")} disabled={!stockOptions.length}>
                Aggiungi
              </Button>
            ) : null}
          </div>
          {materials.error ? <ErrorAlert error={materials.error} className="m-3" /> : null}
          <ul className="divide-y divide-slate-100 text-sm">
            {(materials.data ?? []).map((row) => (
              <li key={row.id} className="flex items-center justify-between gap-2 px-4 py-2">
                <span>
                  <span className="font-medium text-slate-800">{row.item_name}</span>{" "}
                  <span className="text-slate-600">
                    {row.item_code ? `(${row.item_code}) ` : ""}× {row.quantity}
                  </span>
                </span>
                <span className="text-xs text-slate-500">{formatDateTime(row.created_at)}</span>
              </li>
            ))}
            {!(materials.data ?? []).length ? (
              <li className="px-4 py-4 text-center text-xs text-slate-500">
                {stockOptions.length
                  ? "Nessun materiale registrato."
                  : "Nessun articolo disponibile in magazzino."}
              </li>
            ) : null}
          </ul>
        </Card>

        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Conteggio ferri, garze e aghi</h3>
              <p className="text-[11px] text-slate-500">Confronto tra conteggio iniziale e finale.</p>
            </div>
            {canRecord ? (
              <Button variant="secondary" onClick={() => setDialog("count")}>
                Registra conteggio
              </Button>
            ) : null}
          </div>
          {counts.error ? <ErrorAlert error={counts.error} className="m-3" /> : null}
          <ul className="divide-y divide-slate-100 text-sm">
            {(counts.data ?? []).map((row) => (
              <li key={row.id} className="flex items-center justify-between gap-2 px-4 py-2">
                <span>
                  <Badge tone="neutral">{humanize(row.kind)}</Badge>{" "}
                  <span className="font-medium text-slate-800">{row.item_name}</span>{" "}
                  <span className="text-slate-600">
                    {row.initial_count} → {row.final_count}
                  </span>
                </span>
                <Badge tone={row.correct ? "success" : "danger"}>
                  {row.correct ? "Corretto" : "Non corretto"}
                </Badge>
              </li>
            ))}
            {!(counts.data ?? []).length ? (
              <li className="px-4 py-4 text-center text-xs text-slate-500">Nessun conteggio registrato.</li>
            ) : null}
          </ul>
        </Card>
      </div>

      <ActionDialog
        open={dialog === "observation"}
        title="Parametri intraoperatori"
        fields={[
          { name: "pulse", label: "Frequenza cardiaca", type: "number" },
          { name: "systolic_bp", label: "Pressione sistolica", type: "number" },
          { name: "diastolic_bp", label: "Pressione diastolica", type: "number" },
          { name: "spo2", label: "SpO2 (%)", type: "number" },
          { name: "temperature", label: "Temperatura (°C)", type: "number", step: "0.1" },
          { name: "respiratory_rate", label: "Frequenza respiratoria", type: "number" },
        ]}
        submitLabel="Registra"
        size="lg"
        onClose={() => setDialog(null)}
        onSubmit={async (payload) => {
          const values = Object.fromEntries(
            Object.entries(payload).filter(([, value]) => value !== "" && value !== undefined),
          );
          await api.post(`${base}/observations`, { values });
          observations.reload();
        }}
      />

      <ActionDialog
        open={dialog === "medication"}
        title="Farmaco intraoperatorio"
        fields={[
          { name: "drug_name", label: "Farmaco", required: true, full: true },
          { name: "dose", label: "Dose", required: true },
          { name: "route", label: "Via", required: true, defaultValue: "EV" },
          { name: "administered_at", label: "Ora di somministrazione", type: "datetime" },
        ]}
        submitLabel="Aggiungi"
        onClose={() => setDialog(null)}
        onSubmit={async (payload) => {
          await api.post(`${base}/medications`, payload);
          medications.reload();
        }}
      />

      <ActionDialog
        open={dialog === "fluid"}
        title="Fluidi intraoperatori"
        fields={[
          { name: "intake_ml", label: "Entrate (ml)", type: "number", min: 0 },
          { name: "output_ml", label: "Uscite (ml)", type: "number", min: 0 },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Aggiungi"
        onClose={() => setDialog(null)}
        onSubmit={async (payload) => {
          await api.post(`${base}/fluids`, payload);
          fluids.reload();
        }}
      />

      <ActionDialog
        open={dialog === "material"}
        title="Materiale da magazzino"
        fields={[
          {
            name: "item_id",
            label: "Articolo",
            type: "select",
            required: true,
            full: true,
            options: stockOptions,
          },
          { name: "quantity", label: "Quantità", type: "number", min: 1, required: true },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Scarica e registra"
        size="lg"
        onClose={() => setDialog(null)}
        onSubmit={async (payload) => {
          await api.post(`${base}/materials`, payload);
          materials.reload();
          stock.reload();
        }}
      />

      <ActionDialog
        open={dialog === "count"}
        title="Conteggio ferri, garze e aghi"
        fields={[
          {
            name: "kind",
            label: "Categoria",
            type: "select",
            required: true,
            options: COUNT_KINDS,
            defaultValue: "INSTRUMENT",
          },
          { name: "item_name", label: "Descrizione", required: true },
          { name: "initial_count", label: "Conteggio iniziale", type: "number", min: 0, required: true },
          { name: "final_count", label: "Conteggio finale", type: "number", min: 0, required: true },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra"
        size="lg"
        onClose={() => setDialog(null)}
        onSubmit={async (payload) => {
          await api.post(`${base}/item-counts`, payload);
          counts.reload();
        }}
      />
      <button type="button" className="hidden" onClick={refreshAll} aria-hidden="true" />
    </div>
  );
}
