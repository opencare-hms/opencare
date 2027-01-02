// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "./ActionDialog.jsx";
import DataTable from "./DataTable.jsx";
import { Badge, Button, Card, ErrorAlert } from "./ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { useList } from "../lib/useList.js";

const SPECIALTIES = [
  "Cardiologia",
  "Pneumologia",
  "Gastroenterologia",
  "Neurologia",
  "Chirurgia generale",
  "Ortopedia",
  "Urologia",
  "Ginecologia",
  "Nefrologia",
  "Endocrinologia",
  "Infettivologia",
  "Anestesia e rianimazione",
  "Psichiatria",
  "Altro",
];

function statusTone(status) {
  if (status === "DONE") return "success";
  if (status === "CANCELLED") return "danger";
  return "warning";
}

export default function AdmissionConsultationsPanel({ admissionId }) {
  const [requestOpen, setRequestOpen] = useState(false);
  const [selected, setSelected] = useState(null);
  const consultations = useList(`/adt/admissions/${admissionId}/consultations`, {
    limit: 100,
  });

  return (
    <>
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Richieste di consulenza</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Consulenze richieste in reparto e relative risposte.
            </p>
          </div>
          <Button onClick={() => setRequestOpen(true)}>Nuova consulenza</Button>
        </div>
        <DataTable
          loading={consultations.loading}
          error={consultations.error}
          columns={[
            { key: "specialty", label: "Specialità" },
            { key: "reason", label: "Motivo", className: "max-w-xs whitespace-pre-wrap" },
            {
              key: "status",
              label: "Stato",
              render: (row) => <Badge tone={statusTone(row.status)}>{humanize(row.status)}</Badge>,
            },
            { key: "requested_at", label: "Richiesta", render: (row) => formatDateTime(row.requested_at) },
            {
              key: "response",
              label: "Risposta",
              className: "max-w-xs whitespace-pre-wrap",
              render: (row) => row.response || "—",
            },
            {
              key: "actions",
              label: "",
              render: (row) =>
                row.status === "REQUESTED" ? (
                  <Button variant="secondary" onClick={() => setSelected(row)}>
                    Rispondi
                  </Button>
                ) : null,
            },
          ]}
          rows={consultations.items}
          emptyTitle="Nessuna consulenza richiesta"
          emptyDescription="Richiedi una consulenza a una specialità per questo ricovero."
        />
      </Card>

      <ActionDialog
        open={requestOpen}
        title="Nuova richiesta di consulenza"
        fields={[
          { name: "specialty", label: "Specialità", type: "select", required: true, options: SPECIALTIES },
          { name: "reason", label: "Motivo della richiesta", type: "textarea", required: true, rows: 3, full: true },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Invia richiesta"
        onClose={() => setRequestOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/consultations`, payload);
          consultations.reload();
        }}
      />

      <ActionDialog
        open={Boolean(selected)}
        title={`Risposta consulenza ${selected?.specialty ?? ""}`}
        description={selected?.reason}
        fields={[
          { name: "response", label: "Risposta della consulenza", type: "textarea", required: true, rows: 5, full: true },
        ]}
        submitLabel="Registra risposta"
        onClose={() => setSelected(null)}
        onSubmit={async (payload) => {
          await api.post(
            `/adt/admissions/${admissionId}/consultations/${selected.id}/respond`,
            payload,
          );
          consultations.reload();
        }}
      />
    </>
  );
}
