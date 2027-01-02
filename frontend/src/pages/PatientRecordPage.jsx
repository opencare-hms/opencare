// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import RadiologyRequestsPanel from "../components/RadiologyRequestsPanel.jsx";
import PageHeader from "../components/PageHeader.jsx";
import Tabs from "../components/Tabs.jsx";
import { Alert, Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, executeOperation, request } from "../lib/api.js";
import {
  formatDate,
  formatDateTime,
  formatMinutes,
  humanize,
} from "../lib/format.js";
import {
  ALERT_KINDS,
  ALERT_SEVERITY,
  CONSENT_KINDS,
  ER_STATES,
  LOCATION_TYPES,
  PATIENT_STATUS,
  SEX_LABELS,
  TRIAGE,
  label,
  tone,
} from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

const BLOOD_GROUPS = ["0+", "0-", "A+", "A-", "B+", "B-", "AB+", "AB-", "UNKNOWN"];

const EDIT_FIELDS = [
  { name: "last_name", label: "Cognome", required: true },
  { name: "first_name", label: "Nome", required: true },
  { name: "birth_date", label: "Data di nascita", type: "date" },
  { name: "birth_place", label: "Luogo di nascita" },
  {
    name: "sex",
    label: "Sesso",
    type: "select",
    options: Object.entries(SEX_LABELS).map(([value, text]) => ({ value, label: text })),
  },
  {
    name: "blood_group",
    label: "Gruppo sanguigno",
    type: "select",
    options: BLOOD_GROUPS.map((value) => ({ value, label: value })),
  },
  { name: "nationality", label: "Nazionalità" },
  { name: "fiscal_code", label: "Codice fiscale" },
  { name: "health_card", label: "Tessera sanitaria" },
  { name: "phone", label: "Telefono" },
  { name: "email", label: "Email" },
  { name: "address", label: "Indirizzo", full: true },
  { name: "allergies", label: "Allergie", type: "textarea", rows: 2, full: true },
  { name: "clinical_notes", label: "Note cliniche", type: "textarea", rows: 2, full: true },
  {
    name: "identity_confirmed",
    label: "Identità confermata",
    type: "checkbox",
    checkboxLabel: "Documento verificato",
  },
];

const IDENTITY_FIELDS = [
  { name: "last_name", label: "Cognome", required: true },
  { name: "first_name", label: "Nome", required: true },
  { name: "birth_date", label: "Data di nascita", type: "date" },
  {
    name: "sex",
    label: "Sesso",
    type: "select",
    options: Object.entries(SEX_LABELS).map(([value, text]) => ({ value, label: text })),
  },
  { name: "birth_place", label: "Luogo di nascita" },
  { name: "fiscal_code", label: "Codice fiscale" },
  { name: "health_card", label: "Tessera sanitaria" },
];

function Info({ label: title, children }) {
  return (
    <div>
      <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
        {title}
      </dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children || "—"}</dd>
    </div>
  );
}

function TriageChip({ code }) {
  const info = TRIAGE[code];
  return (
    <span
      className={`inline-flex min-w-[26px] justify-center rounded px-1.5 py-0.5 text-[11px] font-bold ${
        info?.chip ?? "bg-slate-100 text-slate-600"
      }`}
    >
      {code ?? "—"}
    </span>
  );
}

export default function PatientRecordPage() {
  const { patientId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState("riepilogo");
  const [editOpen, setEditOpen] = useState(false);
  const [identityOpen, setIdentityOpen] = useState(false);
  const [anonymizeOpen, setAnonymizeOpen] = useState(false);
  const [alertOpen, setAlertOpen] = useState(false);
  const [consentOpen, setConsentOpen] = useState(false);

  const { data: patient, loading, error, reload } = useAsync(
    () => request(`/patients/${patientId}`),
    [patientId],
  );

  const erAccesses = useAsync(
    () =>
      request("/er/accesses?limit=100").then((payload) => {
        const rows = Array.isArray(payload) ? payload : (payload?.items ?? []);
        return rows.filter((access) => access.patient_id === patientId);
      }),
    [patientId],
  );

  const admissions = useList("/adt/admissions", {
    params: { patient_id: patientId },
    limit: 30,
    enabled: tab === "ricoveri",
  });
  const reports = useList("/reports", {
    params: { patient_id: patientId },
    limit: 30,
    enabled: tab === "referti",
  });
  const documents = useList("/documents", {
    params: { patient_id: patientId },
    limit: 30,
    enabled: tab === "documenti",
  });
  const vaccinations = useList("/vaccinations", {
    params: { patient_id: patientId },
    limit: 30,
    enabled: tab === "vaccinazioni",
  });
  const radiology = useAsync(
    () => request(`/radiology/patients/${patientId}`).catch(() => []),
    [patientId],
  );

  if (loading) {
    return (
      <Card>
        <LoadingBlock label="Apertura della cartella…" />
      </Card>
    );
  }

  if (error || !patient) {
    return (
      <Card className="p-5">
        <ErrorAlert error={error} />
        <button
          type="button"
          onClick={() => navigate("/pazienti")}
          className="mt-3 text-sm font-semibold text-teal-700 hover:underline"
        >
          Torna all'anagrafica
        </button>
      </Card>
    );
  }

  const alerts = patient.alerts ?? [];
  const criticalAlerts = alerts.filter(
    (alert) => alert.active !== false && ["HIGH", "CRITICAL"].includes(alert.severity),
  );
  const current = patient.current_status;
  const history = patient.status_history ?? [];

  const editValues = {
    last_name: patient.last_name ?? "",
    first_name: patient.first_name ?? "",
    birth_date: patient.birth_date?.slice(0, 10) ?? "",
    birth_place: patient.birth_place ?? "",
    sex: patient.sex ?? "",
    blood_group: patient.blood_group ?? "",
    nationality: patient.nationality ?? "",
    fiscal_code: patient.fiscal_code ?? "",
    health_card: patient.health_card ?? "",
    phone: patient.phone ?? "",
    email: patient.email ?? "",
    address: patient.address ?? "",
    allergies: patient.allergies ?? "",
    clinical_notes: patient.clinical_notes ?? "",
    identity_confirmed: Boolean(patient.identity_confirmed),
  };

  const tabs = [
    { id: "riepilogo", label: "Riepilogo" },
    { id: "avvisi", label: "Avvisi", count: alerts.length },
    { id: "consensi", label: "Consensi", count: (patient.consents ?? []).length },
    { id: "ps", label: "Pronto soccorso", count: erAccesses.data?.length ?? 0 },
    { id: "ricoveri", label: "Ricoveri" },
    { id: "referti", label: "Referti" },
    { id: "radiologia", label: "Radiologia", count: radiology.data?.length || undefined },
    { id: "documenti", label: "Documenti" },
    { id: "vaccinazioni", label: "Vaccinazioni" },
  ];

  return (
    <div>
      <PageHeader
        backTo="/pazienti"
        backLabel="Anagrafica pazienti"
        eyebrow={patient.is_provisional ? "Cartella provvisoria" : `Cartella ${patient.chart_number}`}
        title={`${patient.last_name} ${patient.first_name}`}
        description={`${SEX_LABELS[patient.sex] ?? "Sesso non noto"}${
          patient.age !== null && patient.age !== undefined ? ` · ${patient.age} anni` : ""
        } · nato a ${patient.birth_place ?? "—"} il ${formatDate(patient.birth_date)}`}
        actions={
          <>
            <Button variant="secondary" onClick={() => setEditOpen(true)}>
              Modifica dati
            </Button>
            {!patient.identity_confirmed ? (
              <Button variant="secondary" onClick={() => setIdentityOpen(true)}>
                Conferma identità
              </Button>
            ) : null}
            <Link to={`/pazienti/${patient.id}/qr`} className="btn btn-secondary">
              QR / braccialetto
            </Link>
            <Link
              to={`/pronto-soccorso?nuovo=1&patient=${patient.id}`}
              className="btn btn-secondary"
            >
              Nuovo accesso PS
            </Link>
            <Link
              to={`/ricoveri?nuovo=1&patient=${patient.id}`}
              className="btn btn-primary"
            >
              Ricovera
            </Link>
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${tone(
            PATIENT_STATUS,
            patient.status,
          )}`}
        >
          {label(PATIENT_STATUS, patient.status)}
        </span>
        <Badge tone={patient.identity_confirmed ? "success" : "warning"}>
          Identità {patient.identity_confirmed ? "confermata" : "da confermare"}
        </Badge>
        {patient.blood_group ? (
          <Badge tone="danger">Gruppo {patient.blood_group}</Badge>
        ) : null}
        {patient.allergies ? (
          <span className="rounded-full bg-rose-600 px-2.5 py-0.5 text-xs font-semibold text-white">
            Allergie: {patient.allergies}
          </span>
        ) : null}
      </div>

      {criticalAlerts.length ? (
        <div className="mb-4 space-y-2">
          {criticalAlerts.map((alert) => (
            <Alert key={alert.id} tone="error">
              <span className="font-semibold">
                {ALERT_KINDS[alert.kind] ?? humanize(alert.kind)} ·{" "}
                {ALERT_SEVERITY[alert.severity]?.label ?? alert.severity}
              </span>{" "}
              — {alert.description}
            </Alert>
          ))}
        </div>
      ) : null}

      <Tabs tabs={tabs} value={tab} onChange={setTab} />

      {tab === "riepilogo" ? (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card className="p-5 xl:col-span-2">
            <h2 className="text-sm font-semibold text-slate-900">Dati anagrafici</h2>
            <dl className="mt-3 grid gap-3 sm:grid-cols-3">
              <Info label="Codice fiscale">{patient.fiscal_code}</Info>
              <Info label="Tessera sanitaria">{patient.health_card}</Info>
              <Info label="STP / ENI">{patient.stp_code ?? patient.eni_code}</Info>
              <Info label="Nazionalità">{patient.nationality}</Info>
              <Info label="Telefono">{patient.phone}</Info>
              <Info label="Email">{patient.email}</Info>
              <div className="sm:col-span-3">
                <Info label="Indirizzo">{patient.address}</Info>
              </div>
              <div className="sm:col-span-3">
                <Info label="Note cliniche">{patient.clinical_notes}</Info>
              </div>
            </dl>

            <h2 className="mt-6 text-sm font-semibold text-slate-900">Identificativi</h2>
            <div className="mt-2">
              <DataTable
                dense
                columns={[
                  { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
                  { key: "value", label: "Valore" },
                  { key: "issuer", label: "Emesso da" },
                  {
                    key: "valid_to",
                    label: "Validità",
                    render: (row) =>
                      `${formatDate(row.valid_from)} → ${formatDate(row.valid_to)}`,
                  },
                  {
                    key: "voided_at",
                    label: "Stato",
                    render: (row) =>
                      row.voided_at ? (
                        <Badge tone="danger">Annullato</Badge>
                      ) : (
                        <Badge tone="success">Valido</Badge>
                      ),
                  },
                ]}
                rows={patient.identifiers ?? []}
                emptyTitle="Nessun identificativo registrato"
              />
            </div>

            <h2 className="mt-6 text-sm font-semibold text-slate-900">
              Contatti di riferimento
            </h2>
            {patient.next_of_kin?.length ? (
              <ul className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200">
                {patient.next_of_kin.map((contact) => (
                  <li key={contact.id} className="flex items-center justify-between px-3 py-2 text-sm">
                    <span>
                      <span className="font-medium text-slate-800">{contact.full_name}</span>
                      <span className="ml-2 text-slate-500">{contact.relationship ?? ""}</span>
                    </span>
                    <span className="text-slate-600">{contact.phone ?? "—"}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-slate-500">Nessun contatto registrato.</p>
            )}
          </Card>

          <div className="space-y-4">
            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Posizione attuale</h2>
              {current ? (
                <div className="mt-2 space-y-1 text-sm">
                  <p className="font-medium text-slate-800">
                    {LOCATION_TYPES[current.location_type] ?? humanize(current.location_type)}
                  </p>
                  <p className="text-slate-600">
                    Aggiornata {formatDateTime(current.updated_at)}
                  </p>
                  <p className="text-slate-600">
                    Condizioni:{" "}
                    {humanize(current.clinical_condition ?? "non definite")}
                  </p>
                </div>
              ) : (
                <p className="mt-2 text-sm text-slate-500">
                  Nessuna posizione attiva: il paziente non risulta ricoverato né in PS.
                </p>
              )}
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">Storico posizioni</h2>
                <Link to="/dove" className="text-xs font-semibold text-teal-700 hover:underline">
                  Dove è ora
                </Link>
              </div>
              {history.length ? (
                <ol className="mt-3 space-y-2">
                  {history.slice(0, 8).map((entry) => (
                    <li key={entry.id} className="text-sm">
                      <p className="font-medium text-slate-800">
                        {LOCATION_TYPES[entry.location_type] ?? humanize(entry.location_type)}
                      </p>
                      <p className="text-xs text-slate-500">
                        {formatDateTime(entry.from_at)} →{" "}
                        {entry.to_at ? formatDateTime(entry.to_at) : "in corso"}
                      </p>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="mt-2 text-sm text-slate-500">Nessuno spostamento registrato.</p>
              )}
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold text-slate-900">Privacy</h2>
              <p className="mt-1 text-xs text-slate-500">
                L'anonimizzazione è irreversibile e cancella i dati identificativi.
              </p>
              <button
                type="button"
                onClick={() => setAnonymizeOpen(true)}
                className="mt-3 text-sm font-semibold text-rose-700 hover:underline"
              >
                Anonimizza cartella (GDPR)
              </button>
            </Card>
          </div>
        </div>
      ) : null}

      {tab === "avvisi" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Avvisi clinici</h2>
            <Button onClick={() => setAlertOpen(true)}>Nuovo avviso</Button>
          </div>
          <DataTable
            columns={[
              {
                key: "kind",
                label: "Tipo",
                render: (row) => ALERT_KINDS[row.kind] ?? humanize(row.kind),
              },
              {
                key: "severity",
                label: "Gravità",
                render: (row) => (
                  <span className={`rounded px-2 py-0.5 text-xs font-medium ${ALERT_SEVERITY[row.severity]?.tone ?? ""}`}>
                    {ALERT_SEVERITY[row.severity]?.label ?? row.severity}
                  </span>
                ),
              },
              { key: "description", label: "Descrizione" },
              {
                key: "active",
                label: "Stato",
                render: (row) =>
                  row.active === false || row.closed_at ? (
                    <Badge tone="neutral">Chiuso</Badge>
                  ) : (
                    <Badge tone="danger">Attivo</Badge>
                  ),
              },
              {
                key: "close",
                label: "",
                align: "right",
                render: (row) =>
                  row.active === false || row.closed_at ? null : (
                    <button
                      type="button"
                      className="text-xs font-semibold text-teal-700 hover:underline"
                      onClick={async (event) => {
                        event.stopPropagation();
                        const reason = window.prompt("Motivo della chiusura dell'avviso:");
                        if (!reason) return;
                        await api.patch(`/patients/${patientId}/alerts/${row.id}`, {
                          reason,
                        });
                        reload();
                      }}
                    >
                      Chiudi
                    </button>
                  ),
              },
            ]}
            rows={alerts}
            emptyTitle="Nessun avviso clinico"
            emptyDescription="Registra allergie, isolamenti o altre condizioni rilevanti."
          />
        </Card>
      ) : null}

      {tab === "consensi" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Consensi</h2>
            <Button onClick={() => setConsentOpen(true)}>Registra consenso</Button>
          </div>
          <DataTable
            columns={[
              {
                key: "kind",
                label: "Tipo",
                render: (row) => CONSENT_KINDS[row.kind] ?? humanize(row.kind),
              },
              {
                key: "granted",
                label: "Esito",
                render: (row) =>
                  row.granted ? (
                    <Badge tone="success">Concesso</Badge>
                  ) : (
                    <Badge tone="danger">Rifiutato</Badge>
                  ),
              },
              { key: "version", label: "Versione" },
              {
                key: "granted_at",
                label: "Data",
                render: (row) => formatDateTime(row.granted_at),
              },
              {
                key: "revoked_at",
                label: "Revoca",
                render: (row) => (row.revoked_at ? formatDateTime(row.revoked_at) : "—"),
              },
              { key: "notes", label: "Note" },
            ]}
            rows={patient.consents ?? []}
            emptyTitle="Nessun consenso registrato"
          />
        </Card>
      ) : null}

      {tab === "ps" ? (
        <Card>
          {erAccesses.loading ? (
            <LoadingBlock label="Caricamento accessi…" />
          ) : (
            <DataTable
              columns={[
                {
                  key: "access_number",
                  label: "Accesso",
                  render: (row) => (
                    <span className="font-mono text-xs">{row.access_number}</span>
                  ),
                },
                {
                  key: "triage_code",
                  label: "Triage",
                  render: (row) => <TriageChip code={row.triage_code} />,
                },
                {
                  key: "state",
                  label: "Stato",
                  render: (row) => ER_STATES[row.state]?.label ?? humanize(row.state),
                },
                {
                  key: "registered_at",
                  label: "Ingresso",
                  render: (row) => formatDateTime(row.registered_at),
                },
                {
                  key: "total_minutes",
                  label: "Permanenza",
                  render: (row) => formatMinutes(row.total_minutes),
                },
              ]}
              rows={erAccesses.data ?? []}
              onRowClick={(row) => navigate(`/pronto-soccorso/${row.id}`)}
              emptyTitle="Nessun accesso in pronto soccorso"
            />
          )}
        </Card>
      ) : null}

      {tab === "ricoveri" ? (
        <Card>
          <DataTable
            columns={[
              { key: "department_name", label: "Reparto" },
              { key: "bed_code", label: "Letto" },
              {
                key: "state",
                label: "Stato",
                render: (row) => humanize(row.state),
              },
              {
                key: "admitted_at",
                label: "Ricovero",
                render: (row) => formatDateTime(row.admitted_at),
              },
              {
                key: "discharged_at",
                label: "Dimissione",
                render: (row) => (row.discharged_at ? formatDateTime(row.discharged_at) : "—"),
              },
            ]}
            rows={admissions.items}
            loading={admissions.loading}
            error={admissions.error}
            onRowClick={(row) => navigate(`/ricoveri/${row.id}`)}
            emptyTitle="Nessun ricovero"
          />
        </Card>
      ) : null}

      {tab === "referti" ? (
        <Card>
          <DataTable
            columns={[
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
              { key: "diagnosis", label: "Diagnosi" },
              {
                key: "created_at",
                label: "Creato",
                render: (row) => formatDateTime(row.created_at),
              },
            ]}
            rows={reports.items}
            loading={reports.loading}
            error={reports.error}
            onRowClick={(row) => navigate(`/referti?open=${row.id}`)}
            emptyTitle="Nessun referto"
          />
        </Card>
      ) : null}

      {tab === "radiologia" ? (
        <RadiologyRequestsPanel
          patientId={patientId}
          patientName={`${patient.last_name} ${patient.first_name}`}
          originLabel="la cartella paziente"
          description="Tutti gli esami di diagnostica per immagini del paziente, da PS, reparto e ambulatorio."
        />
      ) : null}

      {tab === "documenti" ? (
        <Card>
          <DataTable
            columns={[
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              { key: "protocol_number", label: "Protocollo" },
              { key: "status", label: "Stato", render: (row) => humanize(row.status) },
              {
                key: "created_at",
                label: "Creato",
                render: (row) => formatDateTime(row.created_at),
              },
            ]}
            rows={documents.items}
            loading={documents.loading}
            error={documents.error}
            onRowClick={(row) => navigate(`/documenti?open=${row.id}`)}
            emptyTitle="Nessun documento"
          />
        </Card>
      ) : null}

      {tab === "vaccinazioni" ? (
        <Card>
          <DataTable
            columns={[
              { key: "vaccine_code", label: "Vaccino" },
              { key: "dose_number", label: "Dose" },
              {
                key: "administered_on",
                label: "Data",
                render: (row) => formatDate(row.administered_on),
              },
              { key: "lot_number", label: "Lotto" },
              { key: "site", label: "Sede" },
            ]}
            rows={vaccinations.items}
            loading={vaccinations.loading}
            error={vaccinations.error}
            emptyTitle="Nessuna vaccinazione registrata"
          />
        </Card>
      ) : null}

      <ActionDialog
        open={editOpen}
        title="Modifica dati anagrafici"
        description="Le modifiche sono registrate nel registro di audit."
        fields={EDIT_FIELDS}
        initialValues={editValues}
        submitLabel="Salva modifiche"
        size="lg"
        onClose={() => setEditOpen(false)}
        onSubmit={async (payload) => {
          await executeOperation({
            method: "PATCH",
            path: `/patients/${patientId}`,
            body: payload,
            headers: { "If-Match": `"${patient.id}-${patient.version}"` },
          });
          reload();
        }}
      />

      <ActionDialog
        open={identityOpen}
        title="Conferma identità"
        description="Completa i dati identificativi dopo la verifica del documento."
        fields={IDENTITY_FIELDS}
        initialValues={editValues}
        submitLabel="Conferma identità"
        onClose={() => setIdentityOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/patients/${patientId}/confirm-identity`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={anonymizeOpen}
        title="Anonimizza cartella"
        description="Operazione irreversibile: i dati identificativi vengono cancellati e resta solo il dato clinico aggregato."
        fields={[
          {
            name: "reason",
            label: "Motivo della richiesta",
            required: true,
            type: "textarea",
            rows: 3,
            full: true,
          },
        ]}
        submitLabel="Anonimizza definitivamente"
        onClose={() => setAnonymizeOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/patients/${patientId}/gdpr/anonymize`, payload);
          navigate("/pazienti");
        }}
      />

      <ActionDialog
        open={alertOpen}
        title="Nuovo avviso clinico"
        fields={[
          {
            name: "kind",
            label: "Tipo di avviso",
            type: "select",
            required: true,
            options: Object.entries(ALERT_KINDS).map(([value, text]) => ({
              value,
              label: text,
            })),
          },
          {
            name: "severity",
            label: "Gravità",
            type: "select",
            options: Object.entries(ALERT_SEVERITY).map(([value, info]) => ({
              value,
              label: info.label,
            })),
          },
          {
            name: "description",
            label: "Descrizione",
            type: "textarea",
            required: true,
            rows: 3,
            full: true,
          },
        ]}
        submitLabel="Registra avviso"
        onClose={() => setAlertOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/patients/${patientId}/alerts`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={consentOpen}
        title="Registra consenso"
        fields={[
          {
            name: "kind",
            label: "Tipo di consenso",
            type: "select",
            required: true,
            options: Object.entries(CONSENT_KINDS).map(([value, text]) => ({
              value,
              label: text,
            })),
          },
          {
            name: "granted",
            label: "Consenso concesso",
            type: "checkbox",
            checkboxLabel: "Il paziente acconsente",
            defaultValue: true,
          },
          { name: "version", label: "Versione del modulo" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra consenso"
        onClose={() => setConsentOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/patients/${patientId}/consents`, payload);
          reload();
        }}
      />
    </div>
  );
}
