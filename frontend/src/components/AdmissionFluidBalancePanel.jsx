// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "./ActionDialog.jsx";
import DataTable from "./DataTable.jsx";
import { Button, Card, ErrorAlert } from "./ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

const FIELDS = [
  ["intake_oral_ml", "Entrate orali (ml)"],
  ["intake_iv_ml", "Entrate endovenose (ml)"],
  ["intake_other_ml", "Altre entrate (ml)"],
  ["output_urine_ml", "Diuresi (ml)"],
  ["output_drain_ml", "Drenaggi (ml)"],
  ["output_other_ml", "Altre uscite (ml)"],
];

export default function AdmissionFluidBalancePanel({ admissionId }) {
  const [open, setOpen] = useState(false);
  const flow = useAsync(
    () => request(`/adt/admissions/${admissionId}/fluid-balance`),
    [admissionId],
  );
  const data = flow.data;
  const daily = data?.daily ?? [];
  const maxValue = Math.max(
    1,
    ...daily.map((row) => Math.max(row.intake_ml, row.output_ml)),
  );

  return (
    <>
      <Card className="mb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Bilancio idrico</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Entrate e uscite complessive:{" "}
              {data ? `${data.totals.intake_ml} ml in / ${data.totals.output_ml} ml out · bilancio ${data.totals.balance_ml} ml` : "—"}
            </p>
          </div>
          <Button onClick={() => setOpen(true)}>Registra bilancio</Button>
        </div>
        {flow.error ? <ErrorAlert error={flow.error} className="m-3" /> : null}
        <div className="grid gap-3 p-4 sm:grid-cols-3">
          <div className="rounded-lg bg-sky-50 px-3 py-2">
            <p className="text-[11px] uppercase text-sky-700">Entrate totali</p>
            <p className="text-lg font-semibold text-sky-900">{data?.totals.intake_ml ?? 0} ml</p>
          </div>
          <div className="rounded-lg bg-amber-50 px-3 py-2">
            <p className="text-[11px] uppercase text-amber-700">Uscite totali</p>
            <p className="text-lg font-semibold text-amber-900">{data?.totals.output_ml ?? 0} ml</p>
          </div>
          <div className="rounded-lg bg-slate-100 px-3 py-2">
            <p className="text-[11px] uppercase text-slate-600">Bilancio</p>
            <p className="text-lg font-semibold text-slate-900">{data?.totals.balance_ml ?? 0} ml</p>
          </div>
        </div>
      </Card>

      {daily.length ? (
        <Card className="mb-4 p-4">
          <h3 className="text-sm font-semibold text-slate-900">Bilancio per giorno</h3>
          <div className="mt-3 space-y-2">
            {daily.map((row) => (
              <div key={row.day} className="flex items-center gap-3 text-xs">
                <span className="w-24 shrink-0 text-slate-500">{row.day}</span>
                <div className="flex-1 space-y-1">
                  <div className="h-2 rounded bg-sky-500" style={{ width: `${(row.intake_ml / maxValue) * 100}%` }} title={`Entrate ${row.intake_ml} ml`} />
                  <div className="h-2 rounded bg-amber-500" style={{ width: `${(row.output_ml / maxValue) * 100}%` }} title={`Uscite ${row.output_ml} ml`} />
                </div>
                <span className="w-28 shrink-0 text-right tabular-nums text-slate-600">
                  {row.balance_ml >= 0 ? "+" : ""}
                  {row.balance_ml} ml
                </span>
              </div>
            ))}
          </div>
          <p className="mt-2 text-[11px] text-slate-500">Blu: entrate · Arancio: uscite</p>
        </Card>
      ) : null}

      <Card>
        <div className="border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-900">Rilevazioni</h2>
        </div>
        <DataTable
          loading={flow.loading}
          error={flow.error}
          columns={[
            { key: "recorded_at", label: "Quando", render: (row) => formatDateTime(row.recorded_at) },
            { key: "intake_oral_ml", label: "Orali", align: "right" },
            { key: "intake_iv_ml", label: "EV", align: "right" },
            { key: "output_urine_ml", label: "Diuresi", align: "right" },
            { key: "output_drain_ml", label: "Drenaggi", align: "right" },
            { key: "notes", label: "Note", render: (row) => row.notes || "—" },
          ]}
          rows={data?.entries ?? []}
          emptyTitle="Nessuna rilevazione"
          emptyDescription="Registra entrate e uscite per calcolare il bilancio idrico."
        />
      </Card>

      <ActionDialog
        open={open}
        title="Registra bilancio idrico"
        fields={[
          ...FIELDS.map(([name, label]) => ({ name, label, type: "number", min: 0 })),
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra"
        size="lg"
        onClose={() => setOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/fluid-balance`, payload);
          flow.reload();
        }}
      />
    </>
  );
}
