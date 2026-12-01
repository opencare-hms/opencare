// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { request } from "../lib/api.js";
import { formatDateTime } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";
import DataTable from "./DataTable.jsx";
import RadiologyRequestDialog, { PRIORITY_LABELS } from "./RadiologyRequestDialog.jsx";
import { Badge, Button, Card, ErrorAlert } from "./ui.jsx";

const STATUS = {
  REQUESTED: { label: "Richiesta", tone: "neutral" },
  SCHEDULED: { label: "Pianificata", tone: "teal" },
  ARRIVED: { label: "In attesa", tone: "warning" },
  IN_PROGRESS: { label: "In corso", tone: "warning" },
  COMPLETED: { label: "Eseguita", tone: "teal" },
  REPORTED: { label: "Refertata", tone: "success" },
  CANCELLED: { label: "Annullata", tone: "danger" },
  REJECTED: { label: "Respinta", tone: "danger" },
};

export function RadiologyStatusBadge({ status }) {
  const meta = STATUS[status] ?? { label: status, tone: "neutral" };
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}

export function RadiologyPriorityBadge({ priority }) {
  const tone =
    priority === "STAT" ? "danger" : priority === "URGENT" ? "warning" : "neutral";
  return <Badge tone={tone}>{PRIORITY_LABELS[priority] ?? priority}</Badge>;
}

/**
 * Esami radiologici di un paziente, opzionalmente filtrati sul ricovero o
 * sull'accesso in PS. È il punto d'ingresso del reparto dentro le altre schede:
 * mostra stato, priorità e presenza del referto senza cambiare pagina.
 */
export default function RadiologyRequestsPanel({
  patientId,
  patientName,
  encounterId,
  erAccessId,
  originLabel,
  title = "Radiologia",
  description = "Richieste, esecuzione e referto degli esami di diagnostica per immagini.",
  limit = 20,
}) {
  const navigate = useNavigate();
  const [createOpen, setCreateOpen] = useState(false);

  const search = new URLSearchParams({ patient_id: patientId, limit: String(limit) });
  if (encounterId) search.set("encounter_id", encounterId);
  if (erAccessId) search.set("er_access_id", erAccessId);

  const { data, loading, error, reload } = useAsync(
    () => request(`/radiology/requests?${search.toString()}`),
    [patientId, encounterId, erAccessId, limit],
  );
  const rows = Array.isArray(data) ? data : (data?.items ?? []);

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          <p className="text-xs text-slate-500">{description}</p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>Richiedi esame</Button>
      </div>
      {error ? (
        <div className="p-4">
          <ErrorAlert error={error} />
        </div>
      ) : null}
      <DataTable
        dense
        columns={[
          {
            key: "exam_name",
            label: "Esame",
            render: (row) => (
              <span>
                <span className="font-medium text-slate-900">{row.exam_name}</span>
                <span className="ml-1 text-xs text-slate-500">{row.modality}</span>
              </span>
            ),
          },
          {
            key: "priority",
            label: "Priorità",
            render: (row) => <RadiologyPriorityBadge priority={row.priority} />,
          },
          {
            key: "status",
            label: "Stato",
            render: (row) => <RadiologyStatusBadge status={row.status} />,
          },
          {
            key: "requested_at",
            label: "Richiesto",
            render: (row) => (
              <span className="text-xs text-slate-600">
                {formatDateTime(row.requested_at)}
              </span>
            ),
          },
          {
            key: "report_status",
            label: "Referto",
            render: (row) => {
              if (row.report_status === "FINAL") return <Badge tone="success">Firmato</Badge>;
              if (row.report_status === "DRAFT") return <Badge tone="warning">Bozza</Badge>;
              if (row.status === "COMPLETED") {
                return <span className="text-xs font-medium text-amber-700">Da refertare</span>;
              }
              return <span className="text-xs text-slate-400">—</span>;
            },
          },
        ]}
        rows={rows}
        loading={loading}
        emptyTitle="Nessun esame radiologico"
        emptyDescription="Le richieste inviate da PS, reparto o ambulatorio compaiono qui."
        onRowClick={(row) => navigate(`/radiologia?request=${row.id}`)}
      />

      <RadiologyRequestDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={reload}
        patientId={patientId}
        patientName={patientName}
        encounterId={encounterId}
        erAccessId={erAccessId}
        originLabel={originLabel}
      />
    </Card>
  );
}
