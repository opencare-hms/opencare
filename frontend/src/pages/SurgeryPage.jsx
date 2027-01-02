// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import SurgeryExtendedPanel from "../components/SurgeryExtendedPanel.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDate, formatDateTime, humanize, todayIso } from "../lib/format.js";
import { useAsync, useList } from "../lib/useList.js";
import { useAuth } from "../lib/auth.jsx";

const URGENCIES = [
  { value: "ELECTIVE", label: "Programmato" },
  { value: "URGENT", label: "Urgente" },
  { value: "EMERGENCY", label: "Emergenza" },
];

const ANESTHESIA = [
  { value: "NONE", label: "Nessuna" },
  { value: "LOCAL", label: "Locale" },
  { value: "SEDATION", label: "Sedazione" },
  { value: "SPINAL", label: "Spinale / periferica" },
  { value: "GENERAL", label: "Generale" },
  { value: "OTHER", label: "Altro" },
];

function statusTone(status) {
  if (status === "CANCELLED") return "danger";
  if (status === "COMPLETED" || status === "CLOSED") return "success";
  if (status === "IN_PROGRESS") return "warning";
  return "neutral";
}

function ChecklistBadge({ done, label }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${
        done ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-500"
      }`}
    >
      {label}
    </span>
  );
}

function ProcedureDetail({ procedureId, onClose, onChanged }) {
  const { can } = useAuth();
  const canRecord = can("surgery.record");
  const canPlan = can("surgery.plan");
  const [dialog, setDialog] = useState(null);
  const { data, loading, error, reload } = useAsync(
    () => request(`/surgery/procedures/${procedureId}`),
    [procedureId],
  );
  const refresh = () => {
    reload();
    onChanged();
  };

  return (
    <Modal
      open
      size="lg"
      title="Intervento"
      description={data ? `${data.procedure_name ?? ""} · ${data.last_name ?? ""} ${data.first_name ?? ""}` : ""}
      onClose={onClose}
      footer={
        data ? (
          <div className="flex flex-wrap gap-2">
            {canRecord && data.status === "PLANNED" ? (
              <Button
                onClick={async () => {
                  await api.post(`/surgery/procedures/${procedureId}/start`, {});
                  refresh();
                }}
              >
                Avvia intervento
              </Button>
            ) : null}
            {canRecord && data.status !== "COMPLETED" && data.status !== "CANCELLED"
              ? ["SIGN_IN", "TIME_OUT", "SIGN_OUT"].map((phase) => {
                  const field = {
                    SIGN_IN: "sign_in_at",
                    TIME_OUT: "time_out_at",
                    SIGN_OUT: "sign_out_at",
                  }[phase];
                  const done = Boolean(data[field]);
                  return (
                    <Button
                      key={phase}
                      variant="secondary"
                      disabled={done}
                      onClick={async () => {
                        await api.post(`/surgery/procedures/${procedureId}/checklist`, {
                          phase,
                        });
                        refresh();
                      }}
                    >
                      {done ? "✓ " : ""}Check-list {humanize(phase)}
                    </Button>
                  );
                })
              : null}
            {canRecord && data.status === "IN_PROGRESS" ? (
              <Button onClick={() => setDialog("complete")}>Completa intervento</Button>
            ) : null}
            {canRecord && data.status !== "CANCELLED" ? (
              <Button variant="secondary" onClick={() => setDialog("record")}>
                Cartella anestesiologica e registro
              </Button>
            ) : null}
            {canPlan && (data.status === "PLANNED" || data.status === "IN_PROGRESS") ? (
              <Button variant="secondary" onClick={() => setDialog("cancel")}>
                Annulla intervento
              </Button>
            ) : null}
          </div>
        ) : null
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : data ? (
        <div className="space-y-4">
          <dl className="grid gap-3 text-sm sm:grid-cols-3">
            <div><dt className="text-[11px] uppercase text-slate-500">Stato</dt><dd><Badge tone={statusTone(data.status)}>{humanize(data.status)}</Badge></dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Urgenza</dt><dd>{humanize(data.urgency)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Codice</dt><dd>{data.procedure_code ?? "—"}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Paziente</dt><dd>{data.last_name} {data.first_name} ({data.chart_number})</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Previsto</dt><dd>{formatDateTime(data.scheduled_at)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Inizio / fine</dt><dd>{formatDateTime(data.started_at)} → {formatDateTime(data.ended_at)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Anestesia</dt><dd>{humanize(data.anesthesia_type)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Classe ASA</dt><dd>{data.asa_class ?? "—"}</dd></div>
            <div>
              <dt className="text-[11px] uppercase text-slate-500">Check-list</dt>
              <dd className="mt-1 flex flex-wrap gap-1">
                <ChecklistBadge done={Boolean(data.sign_in_at)} label="Sign in" />
                <ChecklistBadge done={Boolean(data.time_out_at)} label="Time out" />
                <ChecklistBadge done={Boolean(data.sign_out_at)} label="Sign out" />
              </dd>
            </div>
          </dl>

          {data.anesthesia_notes ? (
            <div>
              <p className="text-[11px] uppercase text-slate-500">Cartella anestesiologica</p>
              <p className="mt-1 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-sm">{data.anesthesia_notes}</p>
            </div>
          ) : null}
          {data.report ? (
            <div>
              <p className="text-[11px] uppercase text-slate-500">Registro operatorio</p>
              <p className="mt-1 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-sm">{data.report}</p>
              <p className="mt-1 text-xs text-slate-500">
                Campioni: {data.specimens_count ?? "—"} · Perdite ematiche: {data.blood_loss_ml ?? "—"} ml
              </p>
            </div>
          ) : null}
          {data.cancel_reason ? (
            <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              Annullato: {data.cancel_reason}
            </p>
          ) : null}

          {[
            ["premedication", "Premedicazione"],
            ["induction", "Induzione"],
            ["maintenance", "Mantenimento"],
            ["emergence", "Risveglio"],
            ["airway", "Vie aeree"],
            ["monitoring", "Monitoraggio"],
            ["findings", "Reperti intraoperatori"],
            ["closure", "Chiusura"],
            ["team", "Equipe"],
          ].some(([key]) => data[key]) ? (
            <dl className="grid gap-2 text-sm sm:grid-cols-2">
              {[
                ["premedication", "Premedicazione"],
                ["induction", "Induzione"],
                ["maintenance", "Mantenimento"],
                ["emergence", "Risveglio"],
                ["airway", "Vie aeree"],
                ["monitoring", "Monitoraggio"],
                ["findings", "Reperti intraoperatori"],
                ["closure", "Chiusura"],
                ["team", "Equipe"],
              ]
                .filter(([key]) => data[key])
                .map(([key, label]) => (
                  <div key={key}>
                    <dt className="text-[11px] uppercase text-slate-500">{label}</dt>
                    <dd className="whitespace-pre-wrap rounded-lg bg-slate-50 p-2 text-[13px]">
                      {data[key]}
                    </dd>
                  </div>
                ))}
            </dl>
          ) : null}

          <SurgeryExtendedPanel procedureId={procedureId} canRecord={canRecord} />

          <ActionDialog
            open={dialog === "record" || dialog === "complete"}
            title={dialog === "complete" ? "Completa intervento" : "Cartella anestesiologica e registro"}
            fields={[
              { name: "anesthesia_type", label: "Tipo di anestesia", type: "select", options: ANESTHESIA },
              { name: "asa_class", label: "Classe ASA", type: "number", min: 1, max: 5 },
              { name: "anesthesia_notes", label: "Cartella anestesiologica", type: "textarea", rows: 3, full: true },
              { name: "report", label: "Registro operatorio", type: "textarea", rows: 4, full: true },
              { name: "specimens_count", label: "Campioni inviati", type: "number" },
              { name: "blood_loss_ml", label: "Perdite ematiche (ml)", type: "number" },
              { name: "premedication", label: "Premedicazione", type: "textarea", rows: 2, full: true },
              { name: "induction", label: "Induzione", type: "textarea", rows: 2, full: true },
              { name: "maintenance", label: "Mantenimento", type: "textarea", rows: 2, full: true },
              { name: "emergence", label: "Risveglio", type: "textarea", rows: 2, full: true },
              { name: "airway", label: "Vie aeree", full: true },
              { name: "monitoring", label: "Monitoraggio", full: true },
              { name: "findings", label: "Reperti intraoperatori", type: "textarea", rows: 3, full: true },
              { name: "closure", label: "Chiusura", type: "textarea", rows: 2, full: true },
              { name: "team", label: "Equipe", full: true },
            ]}
            size="lg"
            submitLabel={dialog === "complete" ? "Completa" : "Salva"}
            onClose={() => setDialog(null)}
            onSubmit={async (payload) => {
              if (dialog === "complete") {
                await api.post(`/surgery/procedures/${procedureId}/complete`, payload);
              } else {
                await api.put(`/surgery/procedures/${procedureId}/record`, payload);
              }
              refresh();
            }}
          />

          <ActionDialog
            open={dialog === "cancel"}
            title="Annulla intervento"
            fields={[{ name: "reason", label: "Motivo", type: "textarea", rows: 2, full: true, required: true }]}
            submitLabel="Annulla intervento"
            onClose={() => setDialog(null)}
            onSubmit={async (payload) => {
              await api.post(`/surgery/procedures/${procedureId}/cancel`, payload);
              refresh();
            }}
          />
        </div>
      ) : null}
    </Modal>
  );
}

function SessionDetail({ sessionId, onClose, onChanged }) {
  const { can } = useAuth();
  const canPlan = can("surgery.plan");
  const canRecord = can("surgery.record");
  const [procedureId, setProcedureId] = useState("");
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [patient, setPatient] = useState(null);
  const { data, loading, error, reload } = useAsync(
    () => request(`/surgery/sessions/${sessionId}`),
    [sessionId],
  );
  const refresh = () => {
    reload();
    onChanged();
  };

  return (
    <Modal open size="xl" title="Seduta operatoria" description={data ? `${formatDate(data.session_date)} · ${data.room_name ?? "sala non indicata"}` : ""} onClose={onClose}
      footer={
        data ? (
          <div className="flex flex-wrap gap-2">
            {canPlan && data.status !== "CLOSED" && data.status !== "CANCELLED" ? (
              <Button onClick={() => setScheduleOpen(true)}>Nuovo intervento</Button>
            ) : null}
            {canRecord && data.status !== "CLOSED" && data.status !== "CANCELLED" ? (
              <Button
                variant="secondary"
                onClick={async () => {
                  await api.post(`/surgery/sessions/${sessionId}/close`, {});
                  refresh();
                }}
              >
                Chiudi seduta
              </Button>
            ) : null}
            {canPlan && data.status === "PLANNED" ? (
              <Button
                variant="secondary"
                onClick={async () => {
                  await api.post(`/surgery/sessions/${sessionId}/cancel`, {});
                  refresh();
                }}
              >
                Annulla seduta
              </Button>
            ) : null}
          </div>
        ) : null
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : data ? (
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            Stato: <Badge tone={statusTone(data.status)}>{humanize(data.status)}</Badge>{" "}
            · {formatDateTime(data.start_at)} → {formatDateTime(data.end_at)}
          </p>
          <DataTable
            rows={data.procedures ?? []}
            onRowClick={(row) => setProcedureId(row.id)}
            emptyTitle="Nessun intervento in lista"
            columns={[
              { key: "time", label: "Orario", render: (row) => formatDateTime(row.scheduled_at) },
              { key: "procedure_name", label: "Intervento" },
              { key: "patient", label: "Paziente", render: (row) => `${row.last_name ?? ""} ${row.first_name ?? ""}`.trim() },
              { key: "urgency", label: "Urgenza", render: (row) => humanize(row.urgency) },
              { key: "anesthesia_type", label: "Anestesia", render: (row) => humanize(row.anesthesia_type) },
              { key: "status", label: "Stato", render: (row) => <Badge tone={statusTone(row.status)}>{humanize(row.status)}</Badge> },
            ]}
          />
          <p className="text-xs text-slate-500">Tocca una riga per aprire l'intervento: check-list, cartella anestesiologica e registro operatorio.</p>
        </div>
      ) : null}

      <ActionDialog
        open={scheduleOpen}
        title="Nuovo intervento in lista"
        fields={[
          { name: "procedure_name", label: "Intervento", required: true },
          { name: "procedure_code", label: "Codice" },
          { name: "scheduled_at", label: "Orario previsto", type: "datetime" },
          { name: "urgency", label: "Urgenza", type: "select", options: URGENCIES, defaultValue: "ELECTIVE" },
          { name: "anesthesia_type", label: "Anestesia", type: "select", options: ANESTHESIA, defaultValue: "GENERAL" },
          { name: "asa_class", label: "Classe ASA", type: "number", min: 1, max: 5 },
        ]}
        submitLabel="Aggiungi alla lista"
        size="lg"
        onClose={() => {
          setScheduleOpen(false);
          setPatient(null);
        }}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare il paziente.");
          await api.post(`/surgery/sessions/${sessionId}/procedures`, {
            ...payload,
            patient_id: patient.id,
          });
          setPatient(null);
          refresh();
        }}
      >
        <PatientSearchInput selected={patient} onSelect={setPatient} label="Paziente" />
      </ActionDialog>

      {procedureId ? (
        <ProcedureDetail
          procedureId={procedureId}
          onClose={() => setProcedureId("")}
          onChanged={refresh}
        />
      ) : null}
    </Modal>
  );
}

export default function SurgeryPage() {
  const { can } = useAuth();
  const canPlan = can("surgery.plan");
  const [onDate, setOnDate] = useState(todayIso());
  const [sessionId, setSessionId] = useState("");
  const [newOpen, setNewOpen] = useState(false);
  const sessions = useList("/surgery/sessions", {
    params: { on_date: onDate },
    limit: 100,
  });

  return (
    <div>
      <PageHeader
        title="Blocco operatorio"
        description="Sedute operatorie, lista operatoria, check-list di sicurezza, cartella anestesiologica e registro operatorio."
        actions={canPlan ? <Button onClick={() => setNewOpen(true)}>Nuova seduta</Button> : null}
      />

      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="field-label" htmlFor="surgery-date">Data</label>
            <input
              id="surgery-date"
              type="date"
              className="field-input"
              value={onDate}
              onChange={(event) => setOnDate(event.target.value)}
            />
          </div>
          <p className="text-xs text-slate-500">Svuota il campo per vedere tutte le sedute.</p>
        </div>
      </Card>

      <Card className="mt-4">
        <DataTable
          rows={sessions.items}
          loading={sessions.loading}
          error={sessions.error}
          onRowClick={(row) => setSessionId(row.id)}
          emptyTitle="Nessuna seduta"
          emptyDescription="Crea una seduta per iniziare la lista operatoria."
          columns={[
            { key: "session_date", label: "Data", render: (row) => formatDate(row.session_date) },
            { key: "room_name", label: "Sala", render: (row) => row.room_name ?? "—" },
            { key: "start_at", label: "Inizio", render: (row) => formatDateTime(row.start_at) },
            { key: "procedure_count", label: "Interventi", render: (row) => row.procedure_count ?? 0 },
            { key: "completed_count", label: "Completati", render: (row) => row.completed_count ?? 0 },
            { key: "status", label: "Stato", render: (row) => <Badge tone={statusTone(row.status)}>{humanize(row.status)}</Badge> },
          ]}
        />
      </Card>

      <ActionDialog
        open={newOpen}
        title="Nuova seduta operatoria"
        fields={[
          { name: "session_date", label: "Data", type: "date", required: true, defaultValue: todayIso() },
          { name: "start_at", label: "Inizio", type: "datetime" },
          { name: "end_at", label: "Fine", type: "datetime" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Crea seduta"
        onClose={() => setNewOpen(false)}
        onSubmit={async (payload) => {
          const created = await api.post("/surgery/sessions", payload);
          setOnDate(created.session_date);
          setSessionId(created.id);
          sessions.reload();
        }}
      />

      {sessionId ? (
        <SessionDetail
          sessionId={sessionId}
          onClose={() => setSessionId("")}
          onChanged={sessions.reload}
        />
      ) : null}
    </div>
  );
}
