// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import PageHeader from "../components/PageHeader.jsx";
import { IconPlus, IconSearch } from "../components/icons.jsx";
import { Badge, Button, Card, EmptyState, LoadingBlock } from "../components/ui.jsx";
import { api } from "../lib/api.js";
import { formatDate, formatNumber } from "../lib/format.js";
import { PATIENT_STATUS, SEX_LABELS, label, tone } from "../lib/status.js";
import { useDebounced, useList } from "../lib/useList.js";

const CREATE_FIELDS = [
  { name: "last_name", label: "Cognome", required: true, placeholder: "Rossi" },
  { name: "first_name", label: "Nome", required: true, placeholder: "Maria" },
  {
    name: "sex",
    label: "Sesso",
    type: "select",
    options: ["M", "F", "X", "U"].map((value) => ({
      value,
      label: SEX_LABELS[value],
    })),
  },
  { name: "birth_date", label: "Data di nascita", type: "date" },
  { name: "birth_place", label: "Luogo di nascita" },
  { name: "fiscal_code", label: "Codice fiscale" },
  { name: "phone", label: "Telefono" },
  { name: "email", label: "Email", type: "email" },
  { name: "address", label: "Indirizzo", full: true },
  {
    name: "allergies",
    label: "Allergie note",
    type: "textarea",
    rows: 2,
    full: true,
    hint: "Testo libero: viene mostrato in evidenza nella cartella.",
  },
  {
    name: "clinical_notes",
    label: "Note cliniche",
    type: "textarea",
    rows: 2,
    full: true,
  },
  {
    name: "identity_confirmed",
    label: "Identità confermata con documento",
    type: "checkbox",
    defaultValue: true,
    checkboxLabel: "Documento verificato",
    hint: "Senza conferma la cartella si apre, ma non può essere modificata finché l'identità non viene confermata.",
  },
];

const PROVISIONAL_FIELDS = [
  {
    name: "sex",
    label: "Sesso",
    type: "select",
    options: ["M", "F", "X", "U"].map((value) => ({
      value,
      label: SEX_LABELS[value],
    })),
  },
  { name: "phone", label: "Telefono" },
  { name: "address", label: "Provenienza / indirizzo", full: true },
];

async function createPatient(payload) {
  try {
    return await api.post("/patients", payload);
  } catch (error) {
    if (error?.code !== "patient.duplicate_suspected") throw error;
    const candidates = error.params?.candidates ?? [];
    const lines = candidates
      .slice(0, 5)
      .map((candidate) =>
        `${candidate.chart_number ?? "—"} · ${candidate.last_name ?? ""} ${candidate.first_name ?? ""}`.trim(),
      )
      .join("\n");
    const proceed = window.confirm(
      `Trovate cartelle simili in anagrafica:\n${lines || "(dettagli non disponibili)"}\n\nCreare comunque una nuova cartella?`,
    );
    if (!proceed) throw error;
    return api.post("/patients?force=true", payload);
  }
}

export default function PatientsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [term, setTerm] = useState(searchParams.get("q") ?? "");
  const [sex, setSex] = useState("");
  const [status, setStatus] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [provisionalOpen, setProvisionalOpen] = useState(false);

  const query = useDebounced(term.trim(), 300);
  const { items, loading, error, hasMore, loadMore, reload } = useList("/patients", {
    query,
    params: { sex, status },
    limit: 30,
  });

  useEffect(() => {
    setTerm(searchParams.get("q") ?? "");
  }, [searchParams]);

  function onSearch(value) {
    setTerm(value);
    const next = new URLSearchParams(searchParams);
    if (value) next.set("q", value);
    else next.delete("q");
    setSearchParams(next, { replace: true });
  }

  const columns = [
    {
      key: "chart_number",
      label: "Cartella",
      render: (row) => (
        <span className="font-mono text-xs text-slate-600">{row.chart_number}</span>
      ),
    },
    {
      key: "last_name",
      label: "Paziente",
      render: (row) => (
        <div className="flex items-center gap-2">
          <span className="font-medium text-slate-900">
            {row.last_name} {row.first_name}
          </span>
          {row.is_provisional ? (
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
              PROVVISORIO
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: "birth_date",
      label: "Nascita",
      render: (row) => (
        <span className="text-slate-700">
          {formatDate(row.birth_date)}
          {row.age !== null && row.age !== undefined ? (
            <span className="ml-1 text-xs text-slate-500">({row.age} anni)</span>
          ) : null}
        </span>
      ),
    },
    {
      key: "sex",
      label: "Sesso",
      render: (row) => (
        <span className="text-slate-600">{SEX_LABELS[row.sex] ?? "—"}</span>
      ),
    },
    {
      key: "status",
      label: "Stato",
      render: (row) => (
        <span
          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tone(
            PATIENT_STATUS,
            row.status,
          )}`}
        >
          {label(PATIENT_STATUS, row.status)}
        </span>
      ),
    },
    {
      key: "identity_confirmed",
      label: "Identità",
      render: (row) =>
        row.identity_confirmed ? (
          <span className="text-xs font-medium text-emerald-700">Confermata</span>
        ) : (
          <span className="text-xs font-medium text-amber-700">Da confermare</span>
        ),
    },
    {
      key: "open",
      label: "",
      align: "right",
      render: () => (
        <span className="text-xs font-semibold text-teal-700">Apri scheda →</span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Anagrafica pazienti"
        description="Ricerca per cognome, nome o cartella; dalla scheda si accede a ricoveri, accessi, referti e documenti."
        actions={
          <>
            <Button variant="secondary" onClick={() => setProvisionalOpen(true)}>
              Accesso provvisorio
            </Button>
            <Button onClick={() => setCreateOpen(true)}>
              <IconPlus />
              Nuovo paziente
            </Button>
          </>
        }
      />

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
          <div className="relative min-w-[240px] flex-1">
            <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={term}
              onChange={(event) => onSearch(event.target.value)}
              placeholder="Cognome, nome, numero di cartella…"
              className="field-input pl-9"
            />
          </div>
          <select
            value={sex}
            onChange={(event) => setSex(event.target.value)}
            className="field-input w-auto"
            aria-label="Filtra per sesso"
          >
            <option value="">Tutti i sessi</option>
            {Object.entries(SEX_LABELS).map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </select>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="field-input w-auto"
            aria-label="Filtra per stato"
          >
            <option value="">Tutti gli stati</option>
            {Object.entries(PATIENT_STATUS).map(([value, info]) => (
              <option key={value} value={value}>
                {info.label}
              </option>
            ))}
          </select>
          <Badge tone="neutral">{formatNumber(items.length)} visualizzati</Badge>
        </div>

        {loading && !items.length ? (
          <LoadingBlock label="Ricerca pazienti…" />
        ) : (
          <DataTable
            columns={columns}
            rows={items}
            onRowClick={(row) => navigate(`/pazienti/${row.id}`)}
            loading={loading}
            error={error}
            emptyTitle="Nessun paziente trovato"
            emptyDescription="Modifica i criteri di ricerca o registra un nuovo paziente."
            footer={
              hasMore ? (
                <button
                  type="button"
                  onClick={loadMore}
                  className="text-sm font-semibold text-teal-700 hover:underline"
                >
                  Carica altri pazienti
                </button>
              ) : (
                <span className="text-xs text-slate-500">
                  {items.length ? "Fine dell'elenco" : "Nessun risultato"}
                </span>
              )
            }
          />
        )}
      </Card>

      <ActionDialog
        open={createOpen}
        title="Nuovo paziente"
        description="I campi obbligatori sono cognome e nome. Il numero di cartella viene assegnato dal sistema."
        fields={CREATE_FIELDS}
        submitLabel="Registra paziente"
        onClose={() => setCreateOpen(false)}
        onSubmit={async (payload) => {
          const created = await createPatient(payload);
          reload();
          navigate(`/pazienti/${created.id}`);
        }}
        size="lg"
      />

      <ActionDialog
        open={provisionalOpen}
        title="Accesso provvisorio"
        description="Per pazienti non identificabili: viene creata una cartella provvisoria da completare in seguito."
        fields={PROVISIONAL_FIELDS}
        submitLabel="Crea cartella provvisoria"
        onClose={() => setProvisionalOpen(false)}
        onSubmit={async (payload) => {
          const created = await api.post("/patients/provisional", payload);
          reload();
          navigate(`/pazienti/${created.id}`);
        }}
      />

      {!items.length && !loading && !error ? (
        <div className="mt-4">
          <Card>
            <EmptyState
              title="Nessun paziente in elenco"
              description="Registra il primo paziente con il pulsante in alto a destra."
            />
          </Card>
        </div>
      ) : null}
    </div>
  );
}
