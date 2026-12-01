// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDate, formatDateTime, humanize } from "../lib/format.js";
import { useList } from "../lib/useList.js";

const FLOW_TYPES = ["SDO", "ER_ACCESSI", "VACCINAZIONI", "MORBILITA"];

export default function BureaucracyPage() {
  const [tab, setTab] = useState("protocol");
  const [year, setYear] = useState(new Date().getFullYear());
  const [notificationOpen, setNotificationOpen] = useState(false);
  const [notificationPatient, setNotificationPatient] = useState(null);
  const [deadlineOpen, setDeadlineOpen] = useState(false);
  const [archiveOpen, setArchiveOpen] = useState(false);
  const [archivePatient, setArchivePatient] = useState(null);
  const [flowOpen, setFlowOpen] = useState(false);
  const [deadline, setDeadline] = useState(null);

  const protocol = useList("/protocol/register", { params: { year }, limit: 40, enabled: tab === "protocol" });
  const flows = useList("/flows/exports", { limit: 30, enabled: tab === "flows" });
  const notifications = useList("/notifications", { limit: 40, enabled: tab === "notifications" });
  const deadlines = useList("/compliance/deadlines", { limit: 40, enabled: tab === "deadlines" });
  const archive = useList("/archive/items", { limit: 40, enabled: tab === "archive" });

  return (
    <div>
      <PageHeader
        title="Burocrazia e archivio"
        description="Protocollo, flussi informativi, notifiche obbligatorie, scadenze e conservazione documentale."
      />

      <Tabs
        tabs={[
          { id: "protocol", label: "Protocollo" },
          { id: "flows", label: "Flussi" },
          { id: "notifications", label: "Notifiche" },
          { id: "deadlines", label: "Scadenze" },
          { id: "archive", label: "Archivio" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "protocol" ? (
        <Card>
          <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
            <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="field-input w-28" aria-label="Anno" />
            <Button
              variant="secondary"
              onClick={() => downloadFile(`/protocol/register/export?year=${year}`, `protocollo-${year}.csv`)}
            >
              Esporta registro
            </Button>
            <Badge tone="neutral">{protocol.items.length} registrazioni</Badge>
          </div>
          <DataTable
            columns={[
              { key: "formatted_number", label: "Numero", render: (row) => <span className="font-mono text-xs">{row.formatted_number}</span> },
              { key: "document_kind", label: "Documento" },
              { key: "patient_id", label: "Paziente", render: (row) => row.last_name ? `${row.last_name} ${row.first_name}` : "—" },
              { key: "chart_number", label: "Cartella" },
              { key: "registered_at", label: "Registrato", render: (row) => formatDateTime(row.registered_at) },
              { key: "registered_by_username", label: "Operatore" },
            ]}
            rows={protocol.items}
            loading={protocol.loading}
            error={protocol.error}
            emptyTitle="Registro vuoto per l'anno selezionato"
          />
        </Card>
      ) : null}

      {tab === "flows" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Esportazioni</h2>
            <Button onClick={() => setFlowOpen(true)}>Costruisci flusso</Button>
          </div>
          <DataTable
            columns={[
              { key: "flow_type", label: "Flusso" },
              { key: "period_start", label: "Dal", render: (row) => formatDate(row.period_start) },
              { key: "period_end", label: "Al", render: (row) => formatDate(row.period_end) },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
              { key: "records_count", label: "Record" },
              { key: "errors_count", label: "Errori", render: (row) => (row.errors_count ? <Badge tone="danger">{row.errors_count}</Badge> : "0") },
              {
                key: "actions",
                label: "",
                align: "right",
                render: (row) => (
                  <div className="flex justify-end gap-3">
                    {row.status === "DRAFT" ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={async () => { await api.post(`/flows/exports/${row.id}/validate`, {}); flows.reload(); }}>Valida</button>
                    ) : null}
                    {row.status === "VALIDATED" ? (
                      <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={async () => { await api.post(`/flows/exports/${row.id}/close`, {}); flows.reload(); }}>Chiudi</button>
                    ) : null}
                    <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => downloadFile(`/flows/exports/${row.id}/download`, `flusso-${row.id}.${(row.format ?? "csv").toLowerCase()}`)}>Scarica</button>
                  </div>
                ),
              },
            ]}
            rows={flows.items}
            loading={flows.loading}
            error={flows.error}
            emptyTitle="Nessun flusso generato"
          />
        </Card>
      ) : null}

      {tab === "notifications" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Notifiche obbligatorie</h2>
            <Button onClick={() => setNotificationOpen(true)}>Nuova notifica</Button>
          </div>
          <DataTable
            columns={[
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              { key: "patient_id", label: "Paziente (ID)" },
              { key: "disease_code", label: "Patologia" },
              { key: "recipient", label: "Destinatario" },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
              { key: "deadline_at", label: "Scadenza", render: (row) => formatDateTime(row.deadline_at) },
              {
                key: "send",
                label: "",
                align: "right",
                render: (row) =>
                  row.status === "DRAFT" ? (
                    <button
                      type="button"
                      className="text-xs font-semibold text-teal-700 hover:underline"
                      onClick={async () => {
                        await api.patch(`/notifications/${row.id}`, { status: "SENT" });
                        notifications.reload();
                      }}
                    >
                      Invia
                    </button>
                  ) : null,
              },
            ]}
            rows={notifications.items}
            loading={notifications.loading}
            error={notifications.error}
            emptyTitle="Nessuna notifica"
          />
        </Card>
      ) : null}

      {tab === "deadlines" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Scadenze di conformità</h2>
          </div>
          <DataTable
            columns={[
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              { key: "reference_id", label: "Riferimento" },
              { key: "due_at", label: "Scadenza", render: (row) => formatDateTime(row.due_at) },
              { key: "status", label: "Stato", render: (row) => <Badge tone={row.status === "DONE" ? "success" : row.status === "CANCELLED" ? "neutral" : "warning"}>{humanize(row.status)}</Badge> },
              { key: "notes", label: "Note" },
              {
                key: "close",
                label: "",
                align: "right",
                render: (row) =>
                  row.status === "OPEN" ? (
                    <button type="button" className="text-xs font-semibold text-teal-700 hover:underline" onClick={() => setDeadline(row)}>
                      Chiudi
                    </button>
                  ) : null,
              },
            ]}
            rows={deadlines.items}
            loading={deadlines.loading}
            error={deadlines.error}
            emptyTitle="Nessuna scadenza"
          />
        </Card>
      ) : null}

      {tab === "archive" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Archivio documentale</h2>
            <Button onClick={() => setArchiveOpen(true)}>Archivia documento</Button>
          </div>
          <DataTable
            columns={[
              { key: "title", label: "Titolo" },
              { key: "category", label: "Categoria" },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
              { key: "created_at", label: "Archiviato", render: (row) => formatDateTime(row.created_at) },
              { key: "retain_until", label: "Conservare fino al", render: (row) => formatDate(row.retain_until) },
            ]}
            rows={archive.items}
            loading={archive.loading}
            error={archive.error}
            emptyTitle="Archivio vuoto"
          />
        </Card>
      ) : null}

      <ActionDialog
        open={notificationOpen}
        title="Nuova notifica obbligatoria"
        fields={[
          { name: "kind", label: "Tipo", type: "select", required: true, options: ["INFECTIOUS_DISEASE", "INAIL", "JUDICIAL", "VIOLENCE", "OTHER"].map((value) => ({ value, label: humanize(value) })) },
          { name: "disease_code", label: "Codice patologia" },
          { name: "recipient", label: "Destinatario", required: true },
          { name: "deadline_at", label: "Scadenza", type: "datetime" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Crea notifica"
        size="lg"
        onClose={() => {
          setNotificationOpen(false);
          setNotificationPatient(null);
        }}
        onSubmit={async (payload) => {
          if (!notificationPatient) {
            throw new Error("Selezionare il paziente della notifica.");
          }
          await api.post("/notifications", {
            ...payload,
            patient_id: notificationPatient.id,
          });
          notifications.reload();
        }}
      >
        <PatientSearchInput
          selected={notificationPatient}
          onSelect={setNotificationPatient}
        />
      </ActionDialog>

      <ActionDialog
        open={Boolean(deadline)}
        title="Chiudi scadenza"
        fields={[
          { name: "status", label: "Esito", type: "select", defaultValue: "DONE", options: [{ value: "DONE", label: "Completata" }, { value: "CANCELLED", label: "Annullata" }] },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Aggiorna scadenza"
        onClose={() => setDeadline(null)}
        onSubmit={async (payload) => {
          await api.patch(`/compliance/deadlines/${deadline.id}`, payload);
          deadlines.reload();
        }}
      />

      <ActionDialog
        open={archiveOpen}
        title="Archivia documento"
        fields={[
          { name: "title", label: "Titolo", required: true, full: true },
          { name: "category", label: "Categoria", required: true, placeholder: "CLINICAL, ADMINISTRATIVE…" },
          { name: "document_id", label: "Documento (ID)", hint: "Opzionale: collega un documento già emesso." },
          { name: "retain_until", label: "Conservare fino al", type: "date" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Archivia"
        size="lg"
        onClose={() => {
          setArchiveOpen(false);
          setArchivePatient(null);
        }}
        onSubmit={async (payload) => {
          await api.post("/archive/items", {
            ...payload,
            ...(archivePatient ? { patient_id: archivePatient.id } : {}),
          });
          archive.reload();
        }}
      >
        <PatientSearchInput
          selected={archivePatient}
          onSelect={setArchivePatient}
          label="Paziente (opzionale)"
        />
      </ActionDialog>

      <ActionDialog
        open={flowOpen}
        title="Costruisci flusso informativo"
        fields={[
          { name: "flow_type", label: "Flusso", type: "select", required: true, options: FLOW_TYPES.map((value) => ({ value, label: value })) },
          { name: "period_start", label: "Dal", type: "date", required: true },
          { name: "period_end", label: "Al", type: "date", required: true },
          { name: "format", label: "Formato", type: "select", defaultValue: "CSV", options: ["CSV", "XML"] },
        ]}
        submitLabel="Genera flusso"
        onClose={() => setFlowOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/flows/${payload.flow_type}/build`, {
            period_start: payload.period_start,
            period_end: payload.period_end,
            format: payload.format,
          });
          flows.reload();
        }}
      />
    </div>
  );
}
