// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import { IconAmbulance, IconRefresh } from "../components/icons.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, formatMinutes, humanize } from "../lib/format.js";
import { ARRIVAL_MODES, ER_STATES, ER_TERMINAL, TRIAGE, TRIAGE_ORDER } from "../lib/status.js";
import { useAsync } from "../lib/useList.js";
import { SEX_LABELS } from "../lib/status.js";

const ACCESS_FIELDS = [
  {
    name: "arrival_mode",
    label: "Modalità di arrivo",
    type: "select",
    defaultValue: "WALK_IN",
    options: Object.entries(ARRIVAL_MODES).map(([value, text]) => ({
      value,
      label: text,
    })),
  },
  {
    name: "chief_complaint",
    label: "Motivo dell'accesso",
    type: "textarea",
    rows: 2,
    full: true,
    placeholder: "Es. dolore toracico da 30 minuti",
  },
  {
    name: "arrival_notes",
    label: "Note all'accettazione",
    type: "textarea",
    rows: 2,
    full: true,
  },
];

const ANONYMOUS_FIELDS = [
  {
    name: "arrival_mode",
    label: "Modalità di arrivo",
    type: "select",
    defaultValue: "WALK_IN",
    options: Object.entries(ARRIVAL_MODES).map(([value, text]) => ({
      value,
      label: text,
    })),
  },
  {
    name: "sex",
    label: "Sesso",
    type: "select",
    options: Object.entries(SEX_LABELS).map(([value, text]) => ({ value, label: text })),
  },
  {
    name: "chief_complaint",
    label: "Motivo dell'accesso",
    type: "textarea",
    rows: 2,
    full: true,
  },
  { name: "arrival_notes", label: "Note", type: "textarea", rows: 2, full: true },
];

function TriageChip({ code }) {
  const info = TRIAGE[code];
  return (
    <span
      className={`inline-flex min-w-[28px] justify-center rounded px-1.5 py-0.5 text-[11px] font-bold ${
        info?.chip ?? "bg-slate-100 text-slate-600"
      }`}
      title={info?.label ?? "Da assegnare"}
    >
      {code ?? "—"}
    </span>
  );
}

export default function ErPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [newOpen, setNewOpen] = useState(searchParams.get("nuovo") === "1");
  const [anonymousOpen, setAnonymousOpen] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [color, setColor] = useState("");
  const [onlyWaiting, setOnlyWaiting] = useState(false);

  const { data, loading, error, reload } = useAsync(() => request("/er/board"), []);

  useEffect(() => {
    const timer = setInterval(reload, 30000);
    return () => clearInterval(timer);
  }, [reload]);

  useEffect(() => {
    const patientId = searchParams.get("patient");
    if (!patientId) return;
    request(`/patients/${patientId}`)
      .then(setSelectedPatient)
      .catch(() => {});
  }, [searchParams]);

  const accesses = useMemo(() => {
    const rows = [...(data?.accesses ?? [])];
    return rows
      .filter((access) => !ER_TERMINAL.includes(access.state))
      .filter((access) => (color ? access.triage_code === color : true))
      .filter((access) =>
        onlyWaiting ? ["REGISTERED", "WAITING_TRIAGE", "TRIAGED"].includes(access.state) : true,
      )
      .sort((a, b) => {
        const rankA = TRIAGE_ORDER.indexOf(a.triage_code);
        const rankB = TRIAGE_ORDER.indexOf(b.triage_code);
        const ra = rankA === -1 ? 99 : rankA;
        const rb = rankB === -1 ? 99 : rankB;
        if (ra !== rb) return ra - rb;
        return (b.waiting_minutes ?? 0) - (a.waiting_minutes ?? 0);
      });
  }, [data, color, onlyWaiting]);

  function closeNew() {
    // Solo stato locale: riscrivere i parametri URL qui annullerebbe la
    // navigazione verso l'accesso appena creato (onClose è chiamato dopo il
    // submit andato a buon fine).
    setNewOpen(false);
    setAnonymousOpen(false);
    setSelectedPatient(null);
  }

  return (
    <div>
      <PageHeader
        eyebrow={data?.generated_at ? `Aggiornato ${formatDateTime(data.generated_at)}` : undefined}
        title="Pronto soccorso"
        description="Board degli accessi attivi ordinato per codice di triage e tempo di attesa."
        actions={
          <>
            <Button variant="secondary" onClick={reload}>
              <IconRefresh />
              Aggiorna
            </Button>
            <Button variant="secondary" onClick={() => setAnonymousOpen(true)}>
              Accesso anonimo
            </Button>
            <Button onClick={() => setNewOpen(true)}>
              <IconAmbulance />
              Nuovo accesso
            </Button>
          </>
        }
      />

      {error ? <ErrorAlert error={error} className="mb-4" /> : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="In attesa"
          value={data?.waiting_count ?? 0}
          hint="Pazienti non ancora presi in carico"
          tone={(data?.waiting_count ?? 0) > 10 ? "warning" : "default"}
        />
        <StatCard
          label="In attesa di ricovero"
          value={data?.boarding_count ?? 0}
          hint="Boarder in PS"
          tone={(data?.boarding_count ?? 0) > 0 ? "warning" : "default"}
        />
        <StatCard label="Accessi attivi" value={accesses.length} hint="Dopo i filtri" />
        <Card className="p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            Distribuzione triage
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {TRIAGE_ORDER.map((code) => (
              <span
                key={code}
                className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-semibold ${
                  TRIAGE[code].chip
                }`}
              >
                {code}
                <span>{data?.counts_by_color?.[code] ?? 0}</span>
              </span>
            ))}
          </div>
        </Card>
      </div>

      <Card className="mt-4">
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-900">Accessi in carico</h2>
          <select
            value={color}
            onChange={(event) => setColor(event.target.value)}
            className="field-input ml-auto w-auto"
            aria-label="Filtra per codice di triage"
          >
            <option value="">Tutti i codici</option>
            {TRIAGE_ORDER.map((code) => (
              <option key={code} value={code}>
                {TRIAGE[code].label}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={onlyWaiting}
              onChange={(event) => setOnlyWaiting(event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-teal-600"
            />
            Solo in attesa
          </label>
          <Badge tone="neutral">{accesses.length} pazienti</Badge>
        </div>

        {loading && !data ? (
          <LoadingBlock label="Caricamento board…" />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  {["Triage", "Paziente", "Accesso", "Stato", "Stanza", "Attesa", "Percorso"].map(
                    (header) => (
                      <th
                        key={header}
                        className="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500"
                      >
                        {header}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {accesses.map((access) => (
                  <tr
                    key={access.id}
                    onClick={() => navigate(`/pronto-soccorso/${access.id}`)}
                    className="cursor-pointer hover:bg-teal-50/40"
                  >
                    <td className="px-4 py-2.5">
                      <TriageChip code={access.triage_code} />
                    </td>
                    <td className="px-4 py-2.5">
                      <p className="font-medium text-slate-900">
                        {access.patient_name ?? "Accesso anonimo"}
                      </p>
                      <p className="text-xs text-slate-500">
                        {access.chart_number ?? "—"}
                        {access.sex ? ` · ${access.sex}` : ""}
                      </p>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-600">
                      {access.access_number}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`inline-flex rounded px-2 py-0.5 text-xs font-medium ${
                          ER_STATES[access.state]?.tone ?? "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {ER_STATES[access.state]?.label ?? humanize(access.state)}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">
                      {access.room_code ?? "—"}
                      {access.clinician_name ? (
                        <span className="block text-xs text-slate-400">
                          {access.clinician_name}
                        </span>
                      ) : null}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={
                          access.overdue
                            ? "font-semibold text-rose-700"
                            : "text-slate-700"
                        }
                      >
                        {formatMinutes(access.waiting_minutes)}
                      </span>
                      {access.overdue ? (
                        <span className="block text-[11px] font-semibold text-rose-600">
                          oltre soglia
                        </span>
                      ) : null}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">
                      {formatMinutes(access.total_minutes)}
                    </td>
                  </tr>
                ))}
                {!accesses.length && !loading ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                      Nessun accesso attivo con i filtri selezionati.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ActionDialog
        open={newOpen}
        title="Nuovo accesso in pronto soccorso"
        description="Cerca il paziente in anagrafica: se non esiste, registralo prima dalla scheda Pazienti."
        fields={ACCESS_FIELDS}
        submitLabel="Apri accesso"
        size="lg"
        onClose={closeNew}
        onSubmit={async (payload) => {
          if (!selectedPatient) {
            throw new Error("Selezionare un paziente prima di aprire l'accesso.");
          }
          const created = await api.post("/er/accesses", {
            ...payload,
            patient_id: selectedPatient.id,
            source: "ONLINE",
          });
          setNewOpen(false);
          setSelectedPatient(null);
          navigate(`/pronto-soccorso/${created.id}`);
        }}
      >
        <PatientSearchInput selected={selectedPatient} onSelect={setSelectedPatient} />
      </ActionDialog>

      <ActionDialog
        open={anonymousOpen}
        title="Accesso anonimo"
        description="Per pazienti non identificati o non collaboranti: viene creato un accesso senza anagrafica."
        fields={ANONYMOUS_FIELDS}
        submitLabel="Apri accesso anonimo"
        onClose={() => setAnonymousOpen(false)}
        onSubmit={async (payload) => {
          const created = await api.post("/er/accesses/anonymous", {
            ...payload,
            source: "ONLINE",
          });
          setAnonymousOpen(false);
          navigate(`/pronto-soccorso/${created.id}`);
        }}
      />
    </div>
  );
}
