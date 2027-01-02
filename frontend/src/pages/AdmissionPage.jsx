// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import AdmissionConsultationsPanel from "../components/AdmissionConsultationsPanel.jsx";
import AdmissionFluidBalancePanel from "../components/AdmissionFluidBalancePanel.jsx";
import AdmissionProceduresPanel from "../components/AdmissionProceduresPanel.jsx";
import AdmissionQualityPanel from "../components/AdmissionQualityPanel.jsx";
import AdmissionTherapyPanel from "../components/AdmissionTherapyPanel.jsx";
import VitalChart from "../components/VitalChart.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import RadiologyRequestsPanel from "../components/RadiologyRequestsPanel.jsx";
import ReportExtras from "../components/ReportExtras.jsx";
import Tabs from "../components/Tabs.jsx";
import { Alert, Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, describeError, request } from "../lib/api.js";
import { formatDateTime, humanize } from "../lib/format.js";
import {
  ADMISSION_STATE,
  ADMISSION_TYPES,
  CLINICAL_CONDITIONS,
  label,
  tone,
} from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

const NOTE_TYPES = [
  ["ADMISSION", "Ingresso"],
  ["PROGRESS", "Diario clinico"],
  ["CONSULT", "Consulenza"],
  ["PROCEDURE", "Procedura"],
  ["NURSING", "Infermieristica"],
  ["DISCHARGE", "Dimissione"],
];

export default function AdmissionPage() {
  const { admissionId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState("clinica");
  const [transferOpen, setTransferOpen] = useState(false);
  const [dischargeOpen, setDischargeOpen] = useState(false);
  const [letterOpen, setLetterOpen] = useState(false);
  const [letterCourse, setLetterCourse] = useState("");
  const [letterTherapy, setLetterTherapy] = useState("");
  const [letterExtras, setLetterExtras] = useState({ appointments: [], drugs: [] });
  const [letterBusy, setLetterBusy] = useState(false);
  const [letterError, setLetterError] = useState(null);
  const [letterSaved, setLetterSaved] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [diagnosisOpen, setDiagnosisOpen] = useState(false);
  const [interventionOpen, setInterventionOpen] = useState(false);
  const [noteOpen, setNoteOpen] = useState(false);
  const [observationOpen, setObservationOpen] = useState(false);
  const [handoverOpen, setHandoverOpen] = useState(false);
  const [dischargeInitial, setDischargeInitial] = useState(null);

  const { data: admission, loading, error, reload } = useAsync(
    () => request(`/adt/admissions/${admissionId}`),
    [admissionId],
  );
  const departments = useAsync(() => request("/reference/departments"), []);
  const dischargeTypes = useAsync(() => request("/adt/discharge-types"), []);
  const documentTemplates = useList("/document-templates", {
    limit: 100,
    enabled: letterOpen,
  });

  const notes = useList(`/adt/admissions/${admissionId}/notes`, {
    limit: 50,
    enabled: tab === "note",
  });
  const observations = useList(`/adt/admissions/${admissionId}/observations`, {
    limit: 50,
    enabled: tab === "osservazioni",
  });
  const handovers = useList(`/adt/admissions/${admissionId}/handovers`, {
    limit: 50,
    enabled: tab === "consegne",
  });

  if (loading) {
    return (
      <Card>
        <LoadingBlock label="Apertura del ricovero…" />
      </Card>
    );
  }

  if (error || !admission) {
    return (
      <Card className="p-5">
        <ErrorAlert error={error} />
        <button
          type="button"
          onClick={() => navigate("/ricoveri")}
          className="mt-3 text-sm font-semibold text-teal-700 hover:underline"
        >
          Torna ai ricoveri
        </button>
      </Card>
    );
  }

  const active = !admission.discharged_at || admission.discharge_cancelled_at;

  return (
    <div>
      <PageHeader
        backTo="/ricoveri"
        backLabel="Ricoveri"
        eyebrow={`${admission.department_name}${
          admission.bed_code ? ` · letto ${admission.bed_code}` : ""
        }`}
        title={admission.patient_name}
        description={`Cartella ${admission.chart_number} · ${
          ADMISSION_TYPES[admission.admission_type] ?? humanize(admission.admission_type)
        } dal ${formatDateTime(admission.admitted_at)}`}
        actions={
          <>
            <Link to={`/pazienti/${admission.patient_id}`} className="btn btn-secondary">
              Cartella paziente
            </Link>
            <Button
              variant="secondary"
              onClick={() => {
                setLetterSaved(false);
                setLetterError(null);
                setLetterOpen(true);
              }}
            >
              Lettera di dimissione
            </Button>
            {active ? (
              <>
                <Button variant="secondary" onClick={() => setTransferOpen(true)}>
                  Trasferisci
                </Button>
                <Button
                  onClick={async () => {
                    setDischargeInitial(null);
                    try {
                      const suggested = await request(
                        `/adt/admissions/${admissionId}/discharge-suggestions`,
                      );
                      setDischargeInitial({
                        discharge_diagnosis: suggested.discharge_diagnosis ?? "",
                        icd10_discharge: suggested.icd10_discharge ?? "",
                        ...(suggested.notes ? { notes: suggested.notes } : {}),
                      });
                    } catch {
                      setDischargeInitial(null);
                    }
                    setDischargeOpen(true);
                  }}
                >
                  Dimetti
                </Button>
              </>
            ) : (
              <Button variant="secondary" onClick={() => setCancelOpen(true)}>
                Annulla dimissione
              </Button>
            )}
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${tone(
            ADMISSION_STATE,
            admission.state,
          )}`}
        >
          {label(ADMISSION_STATE, admission.state)}
        </span>
        {admission.sdo_ready ? <Badge tone="success">SDO pronta</Badge> : null}
        {admission.discharge_outcome ? (
          <Badge tone="neutral">Esito: {humanize(admission.discharge_outcome)}</Badge>
        ) : null}
        {admission.discharge_cancelled_at ? (
          <Badge tone="warning">Dimissione annullata</Badge>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Degenza"
          value={admission.los_days !== null && admission.los_days !== undefined ? `${admission.los_days} giorni` : "—"}
          hint={`Ingresso ${formatDateTime(admission.admitted_at)}`}
        />
        <StatCard
          label="Reparto e letto"
          value={admission.bed_code ?? "Senza letto"}
          hint={admission.department_name}
        />
        <StatCard
          label="Dimissione"
          value={admission.discharged_at ? formatDateTime(admission.discharged_at) : "In corso"}
          hint={admission.discharge_type_id ? "Tipologia registrata" : "Nessuna tipologia"}
        />
        <StatCard
          label="Diagnosi d'ingresso"
          value={admission.icd10_admitting ?? "—"}
          hint={admission.admitting_diagnosis ?? "Non indicata"}
        />
      </div>

      <div className="mt-5">
        <Tabs
          tabs={[
            { id: "clinica", label: "Clinica", count: (admission.diagnoses?.length ?? 0) + (admission.interventions?.length ?? 0) },
            { id: "radiologia", label: "Radiologia" },
            { id: "prestazioni", label: "Prestazioni" },
            { id: "terapia", label: "Terapia" },
            { id: "bilancio", label: "Bilancio idrico" },
            { id: "consulenze", label: "Consulenze" },
            { id: "qualita", label: "Qualità" },
            { id: "note", label: "Diario e note", count: notes.items.length || undefined },
            { id: "osservazioni", label: "Osservazioni", count: observations.items.length || undefined },
            { id: "consegne", label: "Consegne turno", count: handovers.items.length || undefined },
            { id: "trasferimenti", label: "Trasferimenti", count: admission.transfers?.length ?? 0 },
          ]}
          value={tab}
          onChange={setTab}
        />
      </div>

      {tab === "clinica" ? (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Diagnosi</h2>
              <Button variant="secondary" onClick={() => setDiagnosisOpen(true)}>
                Aggiungi diagnosi
              </Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
                { key: "coding_system", label: "Sistema" },
                { key: "code", label: "Codice" },
                { key: "description", label: "Descrizione" },
                {
                  key: "diagnosed_at",
                  label: "Data",
                  render: (row) => formatDateTime(row.diagnosed_at),
                },
              ]}
              rows={admission.diagnoses ?? []}
              emptyTitle="Nessuna diagnosi registrata"
            />
          </Card>

          <Card>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Interventi</h2>
              <Button variant="secondary" onClick={() => setInterventionOpen(true)}>
                Registra intervento
              </Button>
            </div>
            <DataTable
              dense
              columns={[
                { key: "name", label: "Intervento" },
                { key: "code", label: "Codice" },
                { key: "outcome", label: "Esito", render: (row) => humanize(row.outcome) },
                {
                  key: "started_at",
                  label: "Inizio",
                  render: (row) => formatDateTime(row.started_at),
                },
              ]}
              rows={admission.interventions ?? []}
              emptyTitle="Nessun intervento registrato"
            />
          </Card>
        </div>
      ) : null}

      {tab === "note" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Diario clinico</h2>
            <Button onClick={() => setNoteOpen(true)}>Nuova nota</Button>
          </div>
          <DataTable
            loading={notes.loading}
            error={notes.error}
            columns={[
              { key: "note_type", label: "Tipo", render: (row) => humanize(row.note_type) },
              { key: "body", label: "Testo", className: "max-w-xl whitespace-pre-wrap" },
              {
                key: "recorded_at",
                label: "Registrata",
                render: (row) => formatDateTime(row.recorded_at),
              },
            ]}
            rows={notes.items}
            emptyTitle="Nessuna nota registrata"
          />
        </Card>
      ) : null}

      {tab === "osservazioni" ? (
        <>
          <Card className="mb-4">
            <VitalChart
              observations={observations.items}
              title="Andamento dei parametri (ultima ora, giorno, settimana)"
            />
          </Card>
          <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Osservazioni</h2>
            <Button onClick={() => setObservationOpen(true)}>Registra osservazione</Button>
          </div>
          <DataTable
            loading={observations.loading}
            error={observations.error}
            columns={[
              { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
              {
                key: "measured_at",
                label: "Rilevata",
                render: (row) => formatDateTime(row.measured_at),
              },
              { key: "news2_score", label: "NEWS2", render: (row) => row.news2_score ?? "—" },
              {
                key: "is_abnormal",
                label: "Allarme",
                render: (row) =>
                  row.is_abnormal ? <Badge tone="danger">Anomala</Badge> : <Badge tone="success">Regolare</Badge>,
              },
            ]}
            rows={observations.items}
            emptyTitle="Nessuna osservazione registrata"
          />
          </Card>
        </>
      ) : null}

      {tab === "consegne" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Consegne turno</h2>
            <Button onClick={() => setHandoverOpen(true)}>Nuova consegna</Button>
          </div>
          <DataTable
            loading={handovers.loading}
            error={handovers.error}
            columns={[
              { key: "shift", label: "Turno", render: (row) => humanize(row.shift) },
              { key: "body", label: "Contenuto", className: "max-w-xl whitespace-pre-wrap" },
              { key: "needs", label: "Necessità" },
              {
                key: "recorded_at",
                label: "Registrata",
                render: (row) => formatDateTime(row.recorded_at),
              },
            ]}
            rows={handovers.items}
            emptyTitle="Nessuna consegna registrata"
          />
        </Card>
      ) : null}

      {tab === "radiologia" ? (
        <RadiologyRequestsPanel
          patientId={admission.patient_id}
          patientName={admission.patient_name}
          encounterId={admission.encounter_id}
          originLabel={`il ricovero in ${admission.department_name ?? "reparto"}`}
          description="Esami richiesti durante questo ricovero: stato, esecuzione e referto."
        />
      ) : null}

      {tab === "prestazioni" ? (
        <AdmissionProceduresPanel admissionId={admissionId} />
      ) : null}

      {tab === "terapia" ? <AdmissionTherapyPanel admissionId={admissionId} /> : null}

      {tab === "bilancio" ? <AdmissionFluidBalancePanel admissionId={admissionId} /> : null}

      {tab === "consulenze" ? <AdmissionConsultationsPanel admissionId={admissionId} /> : null}

      {tab === "qualita" ? <AdmissionQualityPanel admissionId={admissionId} /> : null}

      {tab === "trasferimenti" ? (
        <Card>
          <DataTable
            columns={[
              { key: "from_department_id", label: "Da (ID reparto)" },
              { key: "to_department_id", label: "A (ID reparto)" },
              { key: "to_bed_id", label: "Nuovo letto" },
              { key: "reason", label: "Motivo" },
              {
                key: "occurred_at",
                label: "Quando",
                render: (row) => formatDateTime(row.occurred_at),
              },
            ]}
            rows={admission.transfers ?? []}
            emptyTitle="Nessun trasferimento"
          />
        </Card>
      ) : null}

      <ActionDialog
        open={transferOpen}
        title="Trasferimento di reparto"
        fields={[
          {
            name: "to_department_id",
            label: "Reparto di destinazione",
            type: "select",
            required: true,
            options: (departments.data ?? []).map((dept) => ({
              value: dept.id,
              label: dept.name,
            })),
          },
          { name: "to_bed_id", label: "Letto (ID)", hint: "Facoltativo: può essere assegnato dopo." },
          {
            name: "reason",
            label: "Motivo del trasferimento",
            type: "textarea",
            required: true,
            rows: 2,
            full: true,
          },
        ]}
        submitLabel="Trasferisci"
        onClose={() => setTransferOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/transfer`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={dischargeOpen}
        title="Dimissione"
        description="Registra esito e diagnosi di dimissione. La SDO viene predisposta dal sistema."
        initialValues={dischargeInitial ?? {}}
        fields={[
          {
            name: "discharge_outcome",
            label: "Esito",
            type: "select",
            required: true,
            options: [
              ["HOME", "A domicilio"],
              ["TRANSFER", "Trasferito"],
              ["DECEASED", "Deceduto"],
              ["VOLUNTARY", "Dimissione volontaria"],
              ["AGAINST_ADVICE", "Contro parere"],
            ].map(([value, labelText]) => ({ value, label: labelText })),
          },
          {
            name: "discharge_type_id",
            label: "Tipologia di dimissione",
            type: "select",
            options: (dischargeTypes.data ?? []).map((type) => ({
              value: type.id,
              label: type.code,
            })),
          },
          { name: "discharge_diagnosis", label: "Diagnosi di dimissione", full: true },
          {
            name: "icd10_discharge",
            label: "Codice ICD-10",
            hint: "Obbligatorio per la dimissione a domicilio.",
          },
          { name: "notes", label: "Note di dimissione", type: "textarea", rows: 3, full: true },
        ]}
        submitLabel="Registra dimissione"
        size="lg"
        onClose={() => setDischargeOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/discharge`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={cancelOpen}
        title="Annulla dimissione"
        fields={[
          {
            name: "reason",
            label: "Motivo",
            type: "textarea",
            required: true,
            rows: 2,
            full: true,
          },
        ]}
        submitLabel="Annulla dimissione"
        onClose={() => setCancelOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/discharge/cancel`, payload);
          reload();
        }}
      />

      <Modal
        open={letterOpen}
        title="Lettera di dimissione"
        description={`${admission.patient_name} · cartella ${admission.chart_number}`}
        onClose={() => setLetterOpen(false)}
        size="xl"
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => setLetterOpen(false)}
              disabled={letterBusy}
            >
              Chiudi
            </Button>
            <Button
              disabled={
                letterBusy ||
                !letterCourse.trim() ||
                !letterTherapy.trim() ||
                !documentTemplates.items?.length
              }
              onClick={async () => {
                setLetterError(null);
                setLetterBusy(true);
                try {
                  const template = (documentTemplates.items ?? []).find(
                    (item) => item.code === "LETTERA_DIMISSIONE",
                  );
                  const version =
                    (template?.versions ?? []).find((item) => item.published) ??
                    (template?.versions ?? [])[0];
                  if (!template || !version) {
                    throw new Error(
                      "Modello LETTERA_DIMISSIONE non trovato. Eseguire il seed dei modelli.",
                    );
                  }
                  await api.post("/documents", {
                    patient_id: admission.patient_id,
                    ...(admission.encounter_id
                      ? { encounter_id: admission.encounter_id }
                      : {}),
                    kind: "DISCHARGE_LETTER",
                    template_id: template.id,
                    template_version_id: version.id,
                    data: {
                      course: letterCourse.trim(),
                      therapy: letterTherapy.trim(),
                      appointments: (letterExtras.appointments ?? []).filter((item) =>
                        String(item.description ?? "").trim(),
                      ),
                      drugs: letterExtras.drugs ?? [],
                    },
                  });
                  setLetterSaved(true);
                  setLetterOpen(false);
                } catch (caught) {
                  setLetterError(caught);
                } finally {
                  setLetterBusy(false);
                }
              }}
            >
              {letterBusy ? "Creazione…" : "Crea lettera"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          {letterError ? (
            <Alert tone="error">{describeError(letterError)}</Alert>
          ) : null}
          <div>
            <label className="field-label" htmlFor="letter-course">
              Decorso clinico
            </label>
            <textarea
              id="letter-course"
              rows={4}
              className="field-input"
              placeholder="Motivo del ricovero, esami principali, decorso e trattamento."
              value={letterCourse}
              onChange={(event) => setLetterCourse(event.target.value)}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="letter-therapy">
              Terapia e indicazioni
            </label>
            <textarea
              id="letter-therapy"
              rows={3}
              className="field-input"
              placeholder="Terapia consigliata alla dimissione e consigli generali."
              value={letterTherapy}
              onChange={(event) => setLetterTherapy(event.target.value)}
            />
          </div>
          <ReportExtras value={letterExtras} onChange={setLetterExtras} />
          <p className="text-xs text-slate-500">
            La lettera viene creata come bozza nel menu Documenti, dove può essere
            emessa, firmata e scaricata in PDF.
          </p>
        </div>
      </Modal>

      {letterSaved ? (
        <Alert tone="success" className="mb-4">
          Lettera di dimissione creata come bozza.{" "}
          <Link to="/documenti" className="font-semibold underline">
            Vai a Documenti
          </Link>
          .
        </Alert>
      ) : null}

      <ActionDialog
        open={diagnosisOpen}
        title="Nuova diagnosi"
        fields={[
          {
            name: "coding_system",
            label: "Sistema di codifica",
            type: "select",
            defaultValue: "ICD10",
            options: [
              { value: "ICD10", label: "ICD-10" },
              { value: "ICD9CM", label: "ICD-9-CM" },
            ],
          },
          {
            name: "kind",
            label: "Tipo",
            type: "select",
            defaultValue: "SECONDARY",
            options: [
              ["PRIMARY", "Principale"],
              ["SECONDARY", "Secondaria"],
              ["COMPLICATION", "Complicanza"],
              ["COMORBIDITY", "Comorbidità"],
            ].map(([value, labelText]) => ({ value, label: labelText })),
          },
          { name: "code", label: "Codice", required: true },
          { name: "description", label: "Descrizione", full: true },
        ]}
        submitLabel="Registra diagnosi"
        onClose={() => setDiagnosisOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/diagnoses`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={interventionOpen}
        title="Registra intervento"
        fields={[
          { name: "name", label: "Intervento", required: true, full: true },
          { name: "code", label: "Codice" },
          { name: "surgeon_id", label: "Chirurgo (ID utente o username)" },
          {
            name: "outcome",
            label: "Esito",
            type: "select",
            options: [
              ["COMPLETED", "Completato"],
              ["PARTIAL", "Parziale"],
              ["ABANDONED", "Abbandonato"],
            ].map(([value, labelText]) => ({ value, label: labelText })),
          },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra intervento"
        onClose={() => setInterventionOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/interventions`, payload);
          reload();
        }}
      />

      <ActionDialog
        open={noteOpen}
        title="Nuova nota di diario"
        fields={[
          {
            name: "note_type",
            label: "Tipo",
            type: "select",
            defaultValue: "PROGRESS",
            options: NOTE_TYPES.map(([value, labelText]) => ({ value, label: labelText })),
          },
          {
            name: "body",
            label: "Testo",
            type: "textarea",
            required: true,
            rows: 6,
            full: true,
          },
        ]}
        submitLabel="Registra nota"
        onClose={() => setNoteOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/notes`, payload);
          notes.reload();
        }}
      />

      <ActionDialog
        open={observationOpen}
        title="Registra osservazione"
        description="I parametri vanno inseriti come oggetto JSON (es. pressione, frequenza, temperatura)."
        fields={[
          {
            name: "kind",
            label: "Tipo",
            type: "select",
            defaultValue: "VITAL_SIGNS",
            options: [
              ["VITAL_SIGNS", "Parametri vitali"],
              ["PAIN", "Dolore"],
              ["GCS", "Glasgow"],
              ["NEWS2", "NEWS2"],
              ["GLUCOSE", "Glicemia"],
              ["WEIGHT", "Peso"],
              ["HEIGHT", "Altezza"],
              ["URINE_OUTPUT", "Diuresi"],
            ].map(([value, labelText]) => ({ value, label: labelText })),
          },
          {
            name: "values",
            label: "Valori (JSON)",
            type: "json",
            required: true,
            full: true,
            rows: 4,
            placeholder: '{ "systolic_bp": 120, "heart_rate": 78 }',
          },
        ]}
        submitLabel="Registra osservazione"
        onClose={() => setObservationOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/observations`, payload);
          observations.reload();
        }}
      />

      <ActionDialog
        open={handoverOpen}
        title="Consegna turno"
        fields={[
          {
            name: "shift",
            label: "Turno",
            type: "select",
            required: true,
            options: [
              { value: "DAY", label: "Diurno" },
              { value: "NIGHT", label: "Notturno" },
            ],
          },
          {
            name: "body",
            label: "Contenuto della consegna",
            type: "textarea",
            required: true,
            rows: 5,
            full: true,
          },
          { name: "needs", label: "Necessità per il turno successivo", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra consegna"
        onClose={() => setHandoverOpen(false)}
        onSubmit={async (payload) => {
          await api.post(`/adt/admissions/${admissionId}/handovers`, payload);
          handovers.reload();
        }}
      />
    </div>
  );
}
