// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "./ActionDialog.jsx";
import DataTable from "./DataTable.jsx";
import { Badge, Button, Card, ErrorAlert } from "./ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize, todayIso } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";
import { useAuth } from "../lib/auth.jsx";

function statusTone(status) {
  if (status === "GIVEN") return "success";
  if (status === "REFUSED" || status === "OMITTED") return "danger";
  return "neutral";
}

export default function AdmissionTherapyPanel({ admissionId }) {
  const { can } = useAuth();
  const canPrescribe = can("adt.clinical.record");
  const canConfigure = can("admin.config.write");
  const [day, setDay] = useState(todayIso());
  const [prescriptionOpen, setPrescriptionOpen] = useState(false);
  const [timesOpen, setTimesOpen] = useState(false);
  const [refuseTarget, setRefuseTarget] = useState(null);
  const [actionError, setActionError] = useState(null);

  const times = useAsync(() => request("/adt/therapy/times"), []);
  const prescriptions = useAsync(
    () => request(`/adt/admissions/${admissionId}/therapy`),
    [admissionId],
  );
  const schedule = useAsync(
    () => request(`/adt/admissions/${admissionId}/therapy/schedule?day=${day}`),
    [admissionId, day],
  );
  const defaultTimes = times.data?.times ?? [];

  async function administer(slot, status = "GIVEN") {
    setActionError(null);
    try {
      await api.post(
        `/adt/admissions/${admissionId}/therapy/${slot.prescription_id}/administrations`,
        { scheduled_for: slot.scheduled_for, status },
      );
      schedule.reload();
    } catch (caught) {
      setActionError(caught);
    }
  }

  return (
    <>
      {actionError ? <ErrorAlert error={actionError} className="mb-3" /> : null}
      <Card className="mb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Scheda Unica di Terapia</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Prescrizioni attive e somministrazioni previste per il giorno scelto.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-xs text-slate-500" htmlFor="sut-day">
              Giorno
            </label>
            <input
              id="sut-day"
              type="date"
              className="field-input w-auto"
              value={day}
              onChange={(event) => setDay(event.target.value)}
            />
            {canConfigure ? (
              <Button variant="secondary" onClick={() => setTimesOpen(true)}>
                Orari predefiniti
              </Button>
            ) : null}
            {canPrescribe ? (
              <Button onClick={() => setPrescriptionOpen(true)}>Nuova prescrizione</Button>
            ) : null}
          </div>
        </div>
        <DataTable
          loading={schedule.loading}
          error={schedule.error}
          columns={[
            { key: "time", label: "Ora" },
            { key: "drug_name", label: "Farmaco" },
            { key: "dose", label: "Dose" },
            { key: "route", label: "Via" },
            {
              key: "status",
              label: "Stato",
              render: (row) => (
                <Badge tone={statusTone(row.status)}>{humanize(row.status)}</Badge>
              ),
            },
            {
              key: "actions",
              label: "",
              render: (row) =>
                canPrescribe && row.status === "PENDING" ? (
                  <div className="flex gap-1">
                    <Button variant="secondary" onClick={() => administer(row, "GIVEN")}>
                      Somministra
                    </Button>
                    <Button variant="ghost" onClick={() => setRefuseTarget(row)}>
                      Non somministrata
                    </Button>
                  </div>
                ) : null,
            },
          ]}
          rows={schedule.data ?? []}
          emptyTitle="Nessuna somministrazione prevista"
          emptyDescription="Aggiungi una prescrizione per generare gli orari della terapia."
        />
      </Card>

      <Card>
        <div className="border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-900">Prescrizioni</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Orari predefiniti: {(defaultTimes ?? []).join(", ") || "—"}
          </p>
        </div>
        <DataTable
          loading={prescriptions.loading}
          error={prescriptions.error}
          columns={[
            { key: "drug_name", label: "Farmaco" },
            { key: "dose", label: "Dose" },
            { key: "route", label: "Via" },
            { key: "frequency", label: "Frequenza", render: (row) => row.frequency || "—" },
            {
              key: "schedule_times",
              label: "Orari",
              render: (row) => (row.schedule_times ?? []).join(", "),
            },
            {
              key: "active",
              label: "Stato",
              render: (row) => (
                <Badge tone={row.active ? "success" : "neutral"}>
                  {row.active ? "Attiva" : "Sospesa"}
                </Badge>
              ),
            },
            { key: "start_at", label: "Inizio", render: (row) => formatDateTime(row.start_at) },
            {
              key: "actions",
              label: "",
              render: (row) =>
                canPrescribe && row.active ? (
                  <Button
                    variant="ghost"
                    className="text-rose-700"
                    onClick={async () => {
                      await api.post(
                        `/adt/admissions/${admissionId}/therapy/${row.id}/stop`,
                        {},
                      );
                      prescriptions.reload();
                      schedule.reload();
                    }}
                  >
                    Sospendi
                  </Button>
                ) : null,
            },
          ]}
          rows={prescriptions.data ?? []}
          emptyTitle="Nessuna prescrizione"
        />
      </Card>

      <ActionDialog
        open={prescriptionOpen}
        title="Nuova prescrizione terapeutica"
        fields={[
          { name: "drug_name", label: "Farmaco", required: true, full: true },
          { name: "dose", label: "Dose", required: true },
          { name: "route", label: "Via di somministrazione", required: true, defaultValue: "OS" },
          { name: "frequency", label: "Frequenza (es. ogni 8 ore)" },
          {
            name: "schedule_times",
            label: "Orari di somministrazione",
            required: true,
            defaultValue: defaultTimes.join(", ") || "08:00, 20:00",
            full: true,
            hint: "Separare con virgola (es. 08:00, 14:00, 20:00)",
          },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Prescrivi"
        onClose={() => setPrescriptionOpen(false)}
        onSubmit={async (payload) => {
          const list = String(payload.schedule_times ?? "")
            .split(",")
            .map((item) => item.trim())
            .filter(Boolean);
          await api.post(`/adt/admissions/${admissionId}/therapy`, {
            ...payload,
            schedule_times: list,
          });
          prescriptions.reload();
          schedule.reload();
        }}
      />

      <ActionDialog
        open={timesOpen}
        title="Orari predefiniti di somministrazione"
        description="Separare gli orari con virgola (formato HH:MM)."
        initialValues={{ times: defaultTimes.join(", ") }}
        fields={[{ name: "times", label: "Orari", required: true, full: true }]}
        submitLabel="Salva orari"
        onClose={() => setTimesOpen(false)}
        onSubmit={async (payload) => {
          const list = String(payload.times ?? "")
            .split(",")
            .map((item) => item.trim())
            .filter(Boolean);
          await api.put("/adt/therapy/times", { times: list });
          times.reload();
        }}
      />

      <ActionDialog
        open={Boolean(refuseTarget)}
        title="Somministrazione non eseguita"
        description={refuseTarget ? `${refuseTarget.drug_name} · ${refuseTarget.time}` : ""}
        fields={[
          {
            name: "status",
            label: "Motivo",
            type: "select",
            required: true,
            defaultValue: "OMITTED",
            options: [
              { value: "OMITTED", label: "Non eseguita" },
              { value: "REFUSED", label: "Rifiutata dal paziente" },
            ],
          },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra"
        onClose={() => setRefuseTarget(null)}
        onSubmit={async (payload) => {
          await api.post(
            `/adt/admissions/${admissionId}/therapy/${refuseTarget.prescription_id}/administrations`,
            {
              scheduled_for: refuseTarget.scheduled_for,
              status: payload.status,
              notes: payload.notes,
            },
          );
          schedule.reload();
        }}
      />
    </>
  );
}
