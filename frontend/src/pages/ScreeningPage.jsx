// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDate, formatDateTime, humanize, todayIso } from "../lib/format.js";
import { useAsync, useList } from "../lib/useList.js";
import { useAuth } from "../lib/auth.jsx";

const KINDS = [
  { value: "CERVICAL", label: "Cervice uterina (Pap test / HPV)" },
  { value: "MAMMOGRAPHY", label: "Mammella (mammografia)" },
  { value: "COLORECTAL", label: "Colon-retto (S.O.F.)" },
  { value: "CARDIOVASCULAR", label: "Cardiovascolare" },
  { value: "OTHER", label: "Altro" },
];

const OUTCOMES = [
  { value: "NEGATIVE", label: "Negativo" },
  { value: "POSITIVE", label: "Positivo (invio a secondo livello)" },
  { value: "INADEQUATE", label: "Non idoneo" },
  { value: "REFUSED", label: "Rifiutato" },
  { value: "NO_SHOW", label: "Non presentato" },
];

const SECOND_LEVEL = [
  { value: "NEGATIVE", label: "Negativo" },
  { value: "BENIGN", label: "Benigno" },
  { value: "MALIGNANT", label: "Maligno" },
  { value: "INADEQUATE", label: "Non idoneo" },
  { value: "OTHER", label: "Altro" },
];

function statusTone(status) {
  if (status === "REFUSED" || status === "NO_SHOW") return "danger";
  if (status === "PLANNED") return "neutral";
  if (status === "PERFORMED" || status === "CLOSED") return "success";
  return "warning";
}

function Indicator({ label, value, hint }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <p className="text-[11px] uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-xl font-semibold text-slate-900">{value}</p>
      {hint ? <p className="mt-0.5 text-[11px] text-slate-500">{hint}</p> : null}
    </div>
  );
}

export default function ScreeningPage() {
  const { can } = useAuth();
  const canManage = can("screening.manage");
  const [programId, setProgramId] = useState("");
  const [tab, setTab] = useState("invitations");
  const [programOpen, setProgramOpen] = useState(false);
  const [outcomeFor, setOutcomeFor] = useState(null);
  const [secondFor, setSecondFor] = useState(null);
  const [bookFor, setBookFor] = useState(null);
  const [exclusionOpen, setExclusionOpen] = useState(false);
  const [exclusionPatient, setExclusionPatient] = useState(null);
  const [generated, setGenerated] = useState(null);
  const [generateOpen, setGenerateOpen] = useState(false);

  const programs = useList("/screening/programs", { params: { active_only: true }, limit: 100 });

  useEffect(() => {
    if (!programId && programs.items.length) {
      setProgramId(programs.items[0].id);
    }
  }, [programs.items, programId]);

  const program = programs.items.find((row) => row.id === programId) ?? null;
  const indicators = useAsync(
    () => (programId ? request(`/screening/programs/${programId}/indicators`) : Promise.resolve(null)),
    [programId],
  );
  const invitations = useList("/screening/invitations", {
    params: { program_id: programId },
    limit: 100,
    enabled: Boolean(programId) && tab === "invitations",
  });
  const exclusions = useList("/screening/exclusions", {
    params: { program_id: programId },
    limit: 100,
    enabled: Boolean(programId) && tab === "exclusions",
  });

  const dashes = indicators.data?.invitations_total ?? 0;
  const refresh = () => {
    programs.reload();
    indicators.reload();
    invitations.reload();
    exclusions.reload();
  };

  return (
    <div>
      <PageHeader
        title="Screening oncologici"
        description="Programmi di screening: popolazione bersaglio, inviti, solleciti, esclusioni, esiti e approfondimenti di secondo livello."
        actions={
          canManage ? (
            <Button onClick={() => setProgramOpen(true)}>Nuovo programma</Button>
          ) : null
        }
      />

      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[260px] flex-1">
            <label className="field-label" htmlFor="screening-program">
              Programma
            </label>
            <select
              id="screening-program"
              className="field-input"
              value={programId}
              onChange={(event) => setProgramId(event.target.value)}
            >
              <option value="">— Seleziona un programma —</option>
              {programs.items.map((row) => (
                <option key={row.id} value={row.id}>
                  {row.code} · {row.name}
                </option>
              ))}
            </select>
          </div>
          {canManage && programId ? (
            <>
              <Button onClick={() => setGenerateOpen(true)}>Genera inviti</Button>
              <Button variant="secondary" onClick={() => setExclusionOpen(true)}>
                Nuova esclusione
              </Button>
            </>
          ) : null}
        </div>
        {programs.error ? <div className="mt-3"><ErrorAlert error={programs.error} /></div> : null}
        {program ? (
          <p className="mt-3 text-xs text-slate-500">
            {humanize(program.kind)} · fascia {program.age_min ?? "—"}–{program.age_max ?? "—"} anni ·
            sesso {program.target_sex ?? "tutti"} · richiamo ogni {program.interval_months} mesi
          </p>
        ) : (
          <p className="mt-3 text-sm text-slate-500">
            Crea un programma o selezionane uno per gestire gli inviti.
          </p>
        )}
        {generated ? (
          <p className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50 p-2 text-sm text-emerald-800">
            Inviti generati: {generated.created}. Esclusi dalla popolazione bersaglio:{" "}
            {generated.skipped_excluded}.
          </p>
        ) : null}
      </Card>

      {programId ? (
        <div className="mt-4 space-y-4">
          {indicators.loading ? <LoadingBlock /> : null}
          {indicators.error ? <ErrorAlert error={indicators.error} /> : null}
          {indicators.data ? (
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Indicator label="Popolazione bersaglio" value={indicators.data.target_population} />
              <Indicator
                label="Inviti totali"
                value={indicators.data.invitations_total}
                hint={`di cui pianificati: ${indicators.data.invitations_planned}`}
              />
              <Indicator label="Inviti inviati" value={indicators.data.invitations_sent} />
              <Indicator
                label="Estensione"
                value={`${indicators.data.extension_percent}%`}
                hint="inviti / popolazione"
              />
              <Indicator
                label="Adesione"
                value={`${indicators.data.adherence_percent}%`}
                hint="eseguiti / inviti inviati"
              />
              <Indicator
                label="Secondo livello"
                value={`${indicators.data.second_level_done}/${indicators.data.second_level_required}`}
                hint={`positivi: ${indicators.data.positive}`}
              />
            </div>
          ) : null}

          <Tabs
            tabs={[
              { id: "invitations", label: `Inviti (${dashes})` },
              { id: "exclusions", label: "Esclusioni" },
            ]}
            value={tab}
            onChange={setTab}
          />

          {tab === "invitations" ? (
            <Card>
              <DataTable
                rows={invitations.items}
                loading={invitations.loading}
                error={invitations.error}
                emptyTitle="Nessun invito"
                emptyDescription="Usa «Genera inviti» per creare gli inviti dalla popolazione bersaglio."
                columns={[
                  {
                    key: "patient",
                    label: "Persona",
                    render: (row) =>
                      `${row.last_name ?? ""} ${row.first_name ?? ""}`.trim() || row.chart_number,
                  },
                  { key: "chart_number", label: "Cartella" },
                  {
                    key: "scheduled_on",
                    label: "Data invito",
                    render: (row) => formatDate(row.scheduled_on),
                  },
                  { key: "sent_on", label: "Inviato il", render: (row) => formatDate(row.sent_on) },
                  {
                    key: "remind_count",
                    label: "Solleciti",
                    render: (row) => row.remind_count ?? 0,
                  },
                  {
                    key: "status",
                    label: "Stato",
                    render: (row) => (
                      <Badge tone={statusTone(row.status)}>{humanize(row.status)}</Badge>
                    ),
                  },
                  {
                    key: "outcome",
                    label: "Esito",
                    render: (row) =>
                      row.outcome
                        ? humanize(row.outcome)
                        : row.appointment_at
                          ? `Appuntamento ${formatDateTime(row.appointment_at)}`
                          : "—",
                  },
                  {
                    key: "second",
                    label: "Secondo livello",
                    render: (row) =>
                      row.second_level_required
                        ? row.second_level_outcome
                          ? humanize(row.second_level_outcome)
                          : "Da eseguire"
                        : "—",
                  },
                  {
                    key: "actions",
                    label: "Azioni",
                    render: (row) => {
                      if (!canManage) return "—";
                      return (
                        <div className="flex flex-wrap gap-1.5">
                          {row.status === "PLANNED" ? (
                            <Button
                              className="!px-2 !py-1 text-xs"
                              variant="secondary"
                              onClick={async () => {
                                await api.post(`/screening/invitations/${row.id}/send`, {});
                                refresh();
                              }}
                            >
                              Invia
                            </Button>
                          ) : null}
                          {row.status === "SENT" ? (
                            <Button
                              className="!px-2 !py-1 text-xs"
                              variant="secondary"
                              onClick={async () => {
                                await api.post(`/screening/invitations/${row.id}/remind`, {});
                                refresh();
                              }}
                            >
                              Sollecita
                            </Button>
                          ) : null}
                          {row.status === "PLANNED" || row.status === "SENT" ? (
                            <>
                              <Button className="!px-2 !py-1 text-xs" variant="secondary" onClick={() => setBookFor(row)}>
                                Prenota
                              </Button>
                              <Button className="!px-2 !py-1 text-xs" onClick={() => setOutcomeFor(row)}>
                                Esito
                              </Button>
                            </>
                          ) : null}
                          {row.status === "BOOKED" ? (
                            <Button className="!px-2 !py-1 text-xs" onClick={() => setOutcomeFor(row)}>
                              Esito
                            </Button>
                          ) : null}
                          {row.second_level_required && !row.second_level_outcome ? (
                            <Button className="!px-2 !py-1 text-xs" onClick={() => setSecondFor(row)}>
                              Secondo livello
                            </Button>
                          ) : null}
                        </div>
                      );
                    },
                  },
                ]}
              />
            </Card>
          ) : null}

          {tab === "exclusions" ? (
            <Card>
              <DataTable
                rows={exclusions.items}
                loading={exclusions.loading}
                error={exclusions.error}
                emptyTitle="Nessuna esclusione"
                columns={[
                  {
                    key: "patient",
                    label: "Persona",
                    render: (row) =>
                      `${row.last_name ?? ""} ${row.first_name ?? ""}`.trim() || row.chart_number,
                  },
                  { key: "chart_number", label: "Cartella" },
                  { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
                  { key: "reason", label: "Motivo" },
                  {
                    key: "period",
                    label: "Periodo",
                    render: (row) =>
                      row.ends_on
                        ? `${formatDate(row.starts_on)} → ${formatDate(row.ends_on)}`
                        : `dal ${formatDate(row.starts_on)} (sempre)`,
                  },
                  {
                    key: "active",
                    label: "In corso",
                    render: (row) =>
                      row.active ? <Badge tone="danger">Escluso</Badge> : <Badge>Scaduto</Badge>,
                  },
                ]}
              />
            </Card>
          ) : null}
        </div>
      ) : null}

      <ActionDialog
        open={programOpen}
        title="Nuovo programma di screening"
        fields={[
          { name: "code", label: "Codice", required: true, placeholder: "MAMM" },
          { name: "name", label: "Nome", required: true, placeholder: "Screening mammografico" },
          { name: "kind", label: "Tipo", type: "select", required: true, options: KINDS },
          {
            name: "target_sex",
            label: "Sesso bersaglio",
            type: "select",
            options: [
              { value: "F", label: "Femmine" },
              { value: "M", label: "Maschi" },
            ],
          },
          { name: "age_min", label: "Età minima", type: "number", defaultValue: 45 },
          { name: "age_max", label: "Età massima", type: "number", defaultValue: 74 },
          { name: "interval_months", label: "Intervallo di richiamo (mesi)", type: "number", defaultValue: 24 },
        ]}
        submitLabel="Crea programma"
        onClose={() => setProgramOpen(false)}
        onSubmit={async (payload) => {
          const created = await api.post("/screening/programs", payload);
          setProgramId(created.id);
          programs.reload();
        }}
      />

      <ActionDialog
        open={generateOpen}
        title="Genera inviti dalla popolazione bersaglio"
        description="Crea inviti per le persone attive nella fascia di età e sesso del programma, senza esclusioni in corso e senza inviti già aperti."
        fields={[{ name: "max_new", label: "Numero massimo di nuovi inviti", type: "number", defaultValue: 100 }]}
        submitLabel="Genera"
        onClose={() => setGenerateOpen(false)}
        onSubmit={async (payload) => {
          const result = await api.post(
            `/screening/programs/${programId}/invitations/generate`,
            { max_new: Number(payload.max_new) || 100 },
          );
          setGenerated(result);
          refresh();
        }}
      />

      <ActionDialog
        open={Boolean(bookFor)}
        title="Prenota appuntamento"
        fields={[{ name: "appointment_at", label: "Data e ora", type: "datetime", required: true }]}
        submitLabel="Prenota"
        onClose={() => setBookFor(null)}
        onSubmit={async (payload) => {
          await api.post(`/screening/invitations/${bookFor.id}/book`, {
            appointment_at: payload.appointment_at,
          });
          refresh();
        }}
      />

      <ActionDialog
        open={Boolean(outcomeFor)}
        title={`Esito dell'esame · ${outcomeFor?.last_name ?? ""} ${outcomeFor?.first_name ?? ""}`}
        fields={[
          { name: "outcome", label: "Esito", type: "select", required: true, options: OUTCOMES },
          { name: "performed_on", label: "Data dell'esame", type: "date", defaultValue: todayIso() },
          { name: "notes", label: "Note", type: "textarea", rows: 3, full: true },
        ]}
        submitLabel="Registra esito"
        onClose={() => setOutcomeFor(null)}
        onSubmit={async (payload) => {
          await api.post(`/screening/invitations/${outcomeFor.id}/outcome`, payload);
          refresh();
        }}
      />

      <ActionDialog
        open={Boolean(secondFor)}
        title="Esito dell'approfondimento di secondo livello"
        fields={[
          { name: "outcome", label: "Esito", type: "select", required: true, options: SECOND_LEVEL },
          { name: "on", label: "Data", type: "date", defaultValue: todayIso() },
        ]}
        submitLabel="Registra secondo livello"
        onClose={() => setSecondFor(null)}
        onSubmit={async (payload) => {
          await api.post(`/screening/invitations/${secondFor.id}/second-level`, payload);
          refresh();
        }}
      />

      <ActionDialog
        open={exclusionOpen}
        title="Nuova esclusione dallo screening"
        fields={[
          {
            name: "kind",
            label: "Tipo",
            type: "select",
            required: true,
            defaultValue: "TEMPORARY",
            options: [
              { value: "TEMPORARY", label: "Temporanea" },
              { value: "PERMANENT", label: "Definitiva" },
            ],
          },
          { name: "starts_on", label: "Dal", type: "date", defaultValue: todayIso() },
          { name: "ends_on", label: "Al (solo per temporanea)", type: "date" },
          { name: "reason", label: "Motivo", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Salva esclusione"
        onClose={() => {
          setExclusionOpen(false);
          setExclusionPatient(null);
        }}
        onSubmit={async (payload) => {
          if (!exclusionPatient) throw new Error("Selezionare la persona da escludere.");
          await api.post("/screening/exclusions", {
            ...payload,
            program_id: programId,
            patient_id: exclusionPatient.id,
          });
          setExclusionPatient(null);
          exclusions.reload();
          indicators.reload();
        }}
      >
        <PatientSearchInput
          selected={exclusionPatient}
          onSelect={setExclusionPatient}
          label="Persona da escludere"
        />
      </ActionDialog>
    </div>
  );
}
