// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import RadiologyRequestsPanel from "../components/RadiologyRequestsPanel.jsx";
import ReportExtras from "../components/ReportExtras.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, formatMinutes, humanize } from "../lib/format.js";
import {
  ARRIVAL_MODES,
  ER_STATES,
  ER_TERMINAL,
  TRIAGE,
  TRIAGE_ORDER,
  erClosureOutcomes,
  erNextStates,
} from "../lib/status.js";
import { useAsync } from "../lib/useList.js";

const TRIAGE_FIELDS = [
  {
    name: "code_assigned",
    label: "Codice assegnato",
    type: "select",
    options: TRIAGE_ORDER.map((code) => ({ value: code, label: TRIAGE[code].label })),
    hint: "Se omesso il sistema usa il suggerimento calcolato.",
  },
  {
    name: "override_reason",
    label: "Motivo della sovrascrittura",
    hint: "Obbligatorio se il codice differisce dal suggerimento.",
  },
  { name: "systolic_bp", label: "Pressione sistolica", type: "number" },
  { name: "diastolic_bp", label: "Pressione diastolica", type: "number" },
  { name: "heart_rate", label: "Frequenza cardiaca", type: "number" },
  { name: "respiratory_rate", label: "Frequenza respiratoria", type: "number" },
  { name: "spo2", label: "SpO₂ (%)", type: "number" },
  { name: "temperature", label: "Temperatura (°C)", type: "number", step: "0.1" },
  { name: "pain_nrs", label: "Dolore (NRS 0-10)", type: "number" },
  { name: "gcs_total", label: "Glasgow (3-15)", type: "number" },
  { name: "pregnant", label: "Gravidanza", type: "checkbox", checkboxLabel: "In gravidanza" },
  { name: "trauma", label: "Trauma", type: "checkbox", checkboxLabel: "Trauma maggiore" },
  {
    name: "nurse_notes",
    label: "Note infermieristiche",
    type: "textarea",
    rows: 2,
    full: true,
  },
];

const CLOSURE_FIELDS = [
  {
    name: "outcome",
    label: "Esito",
    type: "select",
    required: true,
    options: [
      ["DISCHARGED", "Dimesso a domicilio"],
      ["TRANSFERRED", "Trasferito"],
      ["LEFT_BEFORE_VISIT", "Allontanato prima della visita"],
      ["LEFT_DURING_CARE", "Allontanato durante le cure"],
      ["REFUSED_CARE", "Rifiuto delle cure"],
      ["DECEASED", "Deceduto"],
    ].map(([value, label]) => ({ value, label })),
  },
  { name: "diagnosis", label: "Diagnosi di uscita" },
  {
    name: "closure_reason",
    label: "Motivo della chiusura",
    type: "textarea",
    rows: 2,
    full: true,
    hint: "Obbligatorio per gli esiti diversi dalla dimissione (almeno 10 caratteri).",
  },
  { name: "icd10_code", label: "Codice ICD-10" },
  { name: "therapy", label: "Terapia consigliata", type: "textarea", rows: 2, full: true },
  { name: "destination", label: "Destinazione" },
  {
    name: "ticket_exempt",
    label: "Esenzione ticket",
    type: "checkbox",
    checkboxLabel: "Paziente esente",
  },
  { name: "notes", label: "Note di chiusura", type: "textarea", rows: 2, full: true },
];

export default function ErAccessPage() {
  const { accessId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState("clinica");
  const [triageOpen, setTriageOpen] = useState(false);
  const [transitionOpen, setTransitionOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const radiology = useAsync(
    () =>
      request(`/radiology/requests?er_access_id=${accessId}&limit=100`).catch(() => []),
    [accessId],
  );
  const [assignOptions, setAssignOptions] = useState({ rooms: [], clinicians: [] });
  const [closureOpen, setClosureOpen] = useState(false);
  const [closureExtras, setClosureExtras] = useState({ appointments: [], drugs: [] });

  useEffect(() => {
    if (!assignOpen) return;
    let cancelled = false;
    Promise.all([request("/er/board"), request("/admin/users?limit=100")])
      .then(([board, users]) => {
        if (cancelled) return;
        const list = (value) => (Array.isArray(value) ? value : (value?.items ?? []));
        setAssignOptions({
          rooms: list(board?.rooms).filter((room) => (room.available ?? 0) > 0),
          clinicians: list(users),
        });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [assignOpen]);
  const [noteOpen, setNoteOpen] = useState(false);
  const [medOpen, setMedOpen] = useState(false);
  const [consultOpen, setConsultOpen] = useState(false);

  const { data: access, loading, error, reload } = useAsync(
    () => api.get(`/er/accesses/${accessId}`),
    [accessId],
  );
  const { data: departmentRows } = useAsync(() => api.get("/admin/departments"), []);
  const departments = (departmentRows ?? []).map((department) => ({
    value: department.id,
    label: department.name,
  }));

  if (loading) {
    return (
      <Card>
        <LoadingBlock label="Apertura dell'accesso…" />
      </Card>
    );
  }

  if (error || !access) {
    return (
      <Card className="p-5">
        <ErrorAlert error={error} />
        <button
          type="button"
          onClick={() => navigate("/pronto-soccorso")}
          className="mt-3 text-sm font-semibold text-teal-700 hover:underline"
        >
          Torna al board
        </button>
      </Card>
    );
  }

  const closed = ER_TERMINAL.includes(access.state);
  const triage = access.triage_code;
  const lastTriage = access.triages?.[access.triages.length - 1];
  const closure = access.closure;

  const transitions = access.transitions ?? [];
  const nextStates = erNextStates(access.state);

  return (
    <div>
      <PageHeader
        backTo="/pronto-soccorso"
        backLabel="Board pronto soccorso"
        eyebrow={`Accesso ${access.access_number} · ${
          access.source === "ONLINE" ? "online" : "offline"
        }`}
        title={access.patient_name ?? "Accesso anonimo"}
        description={`${access.chart_number ? `Cartella ${access.chart_number} · ` : ""}${
          access.sex ?? ""
        }${access.birth_date ? ` · nato il ${formatDateTime(access.birth_date).slice(0, 10)}` : ""} · ingresso ${formatDateTime(
          access.registered_at,
        )}`}
        actions={
          <>
            <Link to={`/pazienti/${access.patient_id}`} className="btn btn-secondary">
              Cartella paziente
            </Link>
            <Button onClick={() => setTriageOpen(true)}>
              {lastTriage ? "Rivaluta triage" : "Esegui triage"}
            </Button>
            {!closed ? (
              <Button onClick={() => setClosureOpen(true)}>Chiudi accesso</Button>
            ) : null}
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5 text-sm text-slate-600">
          Triage
          <span
            className={`inline-flex min-w-[30px] justify-center rounded px-1.5 py-0.5 text-xs font-bold ${
              TRIAGE[triage]?.chip ?? "bg-slate-100 text-slate-600"
            }`}
          >
            {triage ?? "—"}
          </span>
          {lastTriage ? (
            <span className="text-xs text-slate-500">
              {TRIAGE[triage]?.label} · {formatDateTime(lastTriage.assessed_at)}
            </span>
          ) : null}
        </span>
        <span
          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
            ER_STATES[access.state]?.tone ?? "bg-slate-100 text-slate-700"
          }`}
        >
          {ER_STATES[access.state]?.label ?? humanize(access.state)}
        </span>
        <Badge tone="neutral">
          Arrivo: {ARRIVAL_MODES[access.arrival_mode] ?? humanize(access.arrival_mode)}
        </Badge>
        {access.wait_target_minutes ? (
          <Badge tone="neutral">Obiettivo {formatMinutes(access.wait_target_minutes)}</Badge>
        ) : null}
        {access.is_anonymous ? <Badge tone="warning">Anonimo</Badge> : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Attesa triage"
          value={formatMinutes(lastTriage?.assessed_at ? undefined : access.wait_target_minutes)}
          hint={`Ingresso ${formatDateTime(access.registered_at)}`}
        />
        <StatCard
          label="Stanza"
          value={access.room_code ?? "—"}
          hint={access.clinician_id ? "Medico assegnato" : "Medico non assegnato"}
        />
        <StatCard
          label="Tempo totale"
          value={formatMinutes(
            access.closed_at
              ? (new Date(access.closed_at) - new Date(access.registered_at)) / 60000
              : (Date.now() - new Date(access.registered_at)) / 60000,
          )}
          hint={access.closed_at ? `Chiuso ${formatDateTime(access.closed_at)}` : "Ancora in corso"}
        />
        <StatCard
          label="Ticket"
          value={access.ticket_due ? "Dovuto" : "Non dovuto"}
          hint={access.is_anonymous ? "Accesso anonimo" : "Da valutare in cassa"}
        />
      </div>

      {!closed ? (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setAssignOpen(true)}>
            Assegna stanza
          </Button>
          <Button variant="secondary" onClick={() => setTransitionOpen(true)}>
            Cambia stato
          </Button>
          <Button variant="secondary" onClick={() => setNoteOpen(true)}>
            Aggiungi nota
          </Button>
          <Button variant="secondary" onClick={() => setMedOpen(true)}>
            Somministra farmaco
          </Button>
          <Button variant="secondary" onClick={() => setConsultOpen(true)}>
            Richiedi consulenza
          </Button>
        </div>
      ) : null}

      <div className="mt-5">
        <Tabs
          tabs={[
            { id: "clinica", label: "Clinica" },
            { id: "triage", label: "Triage", count: access.triages?.length ?? 0 },
            { id: "radiologia", label: "Radiologia", count: radiology.data?.length || undefined },
            { id: "stati", label: "Percorso", count: transitions.length },
            { id: "chiusura", label: "Chiusura" },
          ]}
          value={tab}
          onChange={setTab}
        />
      </div>

      {tab === "clinica" ? (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Motivo dell'accesso</h2>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
              {access.chief_complaint ?? "Non indicato"}
            </p>
            <h2 className="mt-4 text-sm font-semibold text-slate-900">Note di arrivo</h2>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
              {access.arrival_notes ?? "—"}
            </p>
            <p className="mt-4 text-xs text-slate-500">
              Provenienza: {access.referral_source ?? "—"}
            </p>
          </Card>

          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Parametri vitali</h2>
              <span className="text-xs text-slate-500">
                {lastTriage ? formatDateTime(lastTriage.assessed_at) : "Nessun triage"}
              </span>
            </div>
            {lastTriage ? (
              <dl className="grid grid-cols-2 gap-3 px-4 py-3 text-sm sm:grid-cols-3">
                {[
                  ["Pressione", `${lastTriage.systolic_bp ?? "—"}/${lastTriage.diastolic_bp ?? "—"}`],
                  ["Frequenza cardiaca", lastTriage.heart_rate],
                  ["Frequenza respiratoria", lastTriage.respiratory_rate],
                  ["SpO₂", lastTriage.spo2 ? `${lastTriage.spo2}%` : "—"],
                  ["Temperatura", lastTriage.temperature ? `${lastTriage.temperature} °C` : "—"],
                  ["Dolore", lastTriage.pain_nrs],
                  ["Glasgow", lastTriage.gcs_total],
                  ["NEWS2", lastTriage.news2],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-[11px] uppercase tracking-wide text-slate-500">
                      {label}
                    </dt>
                    <dd className="text-slate-800">{value ?? "—"}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="px-4 py-6 text-sm text-slate-500">
                Il triage non è ancora stato eseguito.
              </p>
            )}
          </Card>
        </div>
      ) : null}

      {tab === "triage" ? (
        <Card>
          <DataTable
            columns={[
              {
                key: "sequence",
                label: "#",
                render: (row) => <span className="font-mono text-xs">{row.sequence}</span>,
              },
              {
                key: "code_assigned",
                label: "Codice",
                render: (row) => (
                  <span
                    className={`rounded px-1.5 py-0.5 text-xs font-bold ${
                      TRIAGE[row.code_assigned]?.chip ?? ""
                    }`}
                  >
                    {row.code_assigned}
                  </span>
                ),
              },
              {
                key: "code_suggested",
                label: "Suggerito",
                render: (row) => row.code_suggested ?? "—",
              },
              {
                key: "news2",
                label: "NEWS2",
                render: (row) => row.news2 ?? "—",
              },
              {
                key: "assessed_at",
                label: "Valutato",
                render: (row) => formatDateTime(row.assessed_at),
              },
              {
                key: "override_reason",
                label: "Sovrascrittura",
                render: (row) => row.override_reason ?? "—",
              },
            ]}
            rows={access.triages ?? []}
            emptyTitle="Nessun triage registrato"
          />
        </Card>
      ) : null}

      {tab === "stati" ? (
        <Card>
          <DataTable
            columns={[
              {
                key: "from_state",
                label: "Da",
                render: (row) => ER_STATES[row.from_state]?.label ?? humanize(row.from_state),
              },
              {
                key: "to_state",
                label: "A",
                render: (row) => ER_STATES[row.to_state]?.label ?? humanize(row.to_state),
              },
              { key: "reason", label: "Motivo" },
              {
                key: "occurred_at",
                label: "Quando",
                render: (row) => formatDateTime(row.occurred_at),
              },
              {
                key: "duration_seconds",
                label: "Durata",
                render: (row) => formatMinutes((row.duration_seconds ?? 0) / 60),
              },
            ]}
            rows={transitions}
            emptyTitle="Nessuna transizione registrata"
          />
        </Card>
      ) : null}

      {tab === "radiologia" ? (
        <RadiologyRequestsPanel
          patientId={access.patient_id}
          patientName={access.patient_name}
          erAccessId={accessId}
          originLabel="questo accesso in pronto soccorso"
          description="Esami di imaging richiesti durante l'accesso: priorità, stato e referto."
        />
      ) : null}

      {tab === "chiusura" ? (
        <Card className="p-5">
          {closure ? (
            <dl className="grid gap-4 sm:grid-cols-2">
              {[
                ["Esito", closure.outcome],
                ["Diagnosi", closure.diagnosis],
                ["ICD-10", closure.icd10_code],
                ["Terapia", closure.therapy],
                ["Destinazione", closure.destination],
                ["Chiuso il", formatDateTime(closure.closed_at)],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-[11px] uppercase tracking-wide text-slate-500">{label}</dt>
                  <dd className="text-sm text-slate-800">{value ?? "—"}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-sm text-slate-500">
              L'accesso non è ancora stato chiuso. Usa “Chiudi accesso” per registrare esito e
              diagnosi.
            </p>
          )}
        </Card>
      ) : null}

      <ActionDialog
        open={triageOpen}
        title={lastTriage ? "Rivalutazione del triage" : "Triage"}
        description="I parametri vitali alimentano il punteggio NEWS2 e il suggerimento automatico."
        fields={TRIAGE_FIELDS}
        initialValues={{
          code_assigned: "",
          systolic_bp: lastTriage?.systolic_bp ?? "",
          diastolic_bp: lastTriage?.diastolic_bp ?? "",
          heart_rate: lastTriage?.heart_rate ?? "",
          respiratory_rate: lastTriage?.respiratory_rate ?? "",
          spo2: lastTriage?.spo2 ?? "",
          temperature: lastTriage?.temperature ?? "",
          pain_nrs: lastTriage?.pain_nrs ?? "",
          gcs_total: lastTriage?.gcs_total ?? "",
        }}
        submitLabel={lastTriage ? "Registra rivalutazione" : "Registra triage"}
        size="lg"
        onClose={() => setTriageOpen(false)}
        onSubmit={async (payload) => {
          const path = lastTriage
            ? `/er/accesses/${accessId}/retriage`
            : `/er/accesses/${accessId}/triage`;
          try {
            await api.post(path, payload);
          } catch (error) {
            // Il triage è ammesso solo da WAITING_TRIAGE: se l'accesso è
            // ancora registrato lo si mette in coda e si ritenta una volta.
            const stillRegistered =
              error?.code === "er.triage_wrong_state" &&
              error.params?.state === "REGISTERED";
            if (lastTriage || !stillRegistered) throw error;
            await api.post(`/er/accesses/${accessId}/transitions`, {
              to_state: "WAITING_TRIAGE",
              reason: "accettazione",
            });
            await api.post(path, payload);
          }
          reload();
        }}
      />

      <ActionDialog
        open={transitionOpen}
        title="Cambia stato del percorso"
        fields={[
          {
            name: "to_state",
            label: "Nuovo stato",
            type: "select",
            required: true,
            options: nextStates.map((state) => ({
              value: state,
              label: ER_STATES[state]?.label ?? state,
            })),
          },
          {
            name: "proposed_department_id",
            label: "Reparto proposto",
            type: "select",
            options: departments,
            hint: "Obbligatorio per passare a “In attesa ricovero”. Con “In visita” il medico è chi esegue l'operazione.",
          },
          { name: "reason", label: "Motivo", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra transizione"
        onClose={() => setTransitionOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/transitions`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={assignOpen}
        title="Assegna stanza e medico"
        fields={[
          {
            name: "room_id",
            label: "Stanza",
            type: "select",
            required: true,
            options: assignOptions.rooms.map((room) => ({
              value: room.id,
              label: `${room.name} · ${room.available} posti liberi`,
            })),
          },
          {
            name: "clinician_id",
            label: "Medico",
            type: "select",
            options: assignOptions.clinicians.map((user) => ({
              value: user.id,
              label: user.full_name ?? user.username,
            })),
          },
        ]}
        submitLabel="Assegna"
        onClose={() => setAssignOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/assign`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={closureOpen}
        title="Chiusura dell'accesso"
        description="Registra esito e diagnosi: da questo momento l'accesso è chiuso."
        fields={CLOSURE_FIELDS.map((field) =>
          field.name === "outcome"
            ? {
                ...field,
                options: erClosureOutcomes(access.state).map((value) => ({
                  value,
                  label: ER_STATES[value]?.label ?? value,
                })),
              }
            : field,
        )}
        submitLabel="Chiudi accesso"
        size="lg"
        onClose={() => {
          setClosureOpen(false);
          setClosureExtras({ appointments: [], drugs: [] });
        }}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/closure`, {
            ...payload,
            appointments: (closureExtras.appointments ?? []).filter((item) =>
              String(item.description ?? "").trim(),
            ),
            drugs: closureExtras.drugs ?? [],
          });
          setClosureExtras({ appointments: [], drugs: [] });
          reload();
        }}
      >
        <ReportExtras value={closureExtras} onChange={setClosureExtras} />
      </ActionDialog>

      <ActionDialog
        open={noteOpen}
        title="Nuova nota clinica"
        fields={[
          {
            name: "note_type",
            label: "Tipo",
            type: "select",
            defaultValue: "MEDICAL",
            options: [
              ["MEDICAL", "Medica"],
              ["NURSING", "Infermieristica"],
              ["PROCEDURE", "Procedura"],
              ["COMMUNICATION", "Comunicazione"],
            ].map(([value, label]) => ({ value, label })),
          },
          {
            name: "body",
            label: "Testo della nota",
            type: "textarea",
            required: true,
            rows: 5,
            full: true,
          },
        ]}
        submitLabel="Registra nota"
        onClose={() => setNoteOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/notes`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={medOpen}
        title="Somministrazione farmaco"
        fields={[
          { name: "drug_name", label: "Farmaco", required: true },
          { name: "dose", label: "Dose", required: true, placeholder: "Es. 500 mg" },
          {
            name: "route",
            label: "Via",
            type: "select",
            required: true,
            options: ["ENDOVENA", "ORALE", "INTRAMUSCOLO", "SOTTOCUTANEO", "INALATORIA"],
          },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra somministrazione"
        onClose={() => setMedOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/medications`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={consultOpen}
        title="Richiesta di consulenza"
        fields={[
          {
            name: "specialty",
            label: "Specialità",
            required: true,
            placeholder: "Es. Cardiologia",
          },
        ]}
        submitLabel="Richiedi consulenza"
        onClose={() => setConsultOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/er/accesses/${accessId}/consultations`, payload);
          reload();
        }}
      />
    </div>
  );
}
