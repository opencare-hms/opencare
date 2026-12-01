// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDate, formatDateTime, humanize, todayIso } from "../lib/format.js";
import { useAsync, useList } from "../lib/useList.js";

function PregnancyDetail({ pregnancyId, onClose }) {
  const [visitOpen, setVisitOpen] = useState(false);
  const [deliveryOpen, setDeliveryOpen] = useState(false);
  const { data, loading, error, reload } = useAsync(
    () => request(`/maternal/pregnancies/${pregnancyId}`),
    [pregnancyId],
  );

  const pregnancy = data?.pregnancy ?? {};

  return (
    <Modal
      open
      size="xl"
      title={`Gravidanza · ${data?.patient?.full_name ?? data?.patient?.last_name ?? pregnancyId}`}
      description={`${humanize(pregnancy.status ?? "")} · rischio ${humanize(pregnancy.risk_level ?? "—")}`}
      onClose={onClose}
      footer={
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => setVisitOpen(true)}>Nuova visita</Button>
          {pregnancy.status === "ACTIVE" ? <Button onClick={() => setDeliveryOpen(true)}>Registra parto</Button> : null}
        </div>
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : (
        <div className="space-y-4">
          <dl className="grid gap-3 sm:grid-cols-4 text-sm">
            <div><dt className="text-[11px] uppercase text-slate-500">Ultima mestruazione</dt><dd>{formatDate(pregnancy.lmp)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Parto previsto</dt><dd>{formatDate(pregnancy.edd)}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Gravidanze / parti</dt><dd>{pregnancy.gravida ?? "—"} / {pregnancy.para ?? "—"}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Note</dt><dd>{pregnancy.notes ?? "—"}</dd></div>
          </dl>

          <div>
            <h3 className="text-sm font-semibold text-slate-900">Visite ostetriche</h3>
            <DataTable
              dense
              columns={[
                { key: "visited_at", label: "Data", render: (row) => formatDate(row.visited_at) },
                { key: "gestational_week", label: "Settimana" },
                { key: "weight_kg", label: "Peso (kg)" },
                { key: "pa_systolic", label: "PA", render: (row) => `${row.pa_systolic ?? "—"}/${row.pa_diastolic ?? "—"}` },
                { key: "findings", label: "Reperti" },
                { key: "risk_level", label: "Rischio", render: (row) => humanize(row.risk_level) },
              ]}
              rows={data?.visits ?? []}
              emptyTitle="Nessuna visita"
            />
          </div>

          {data?.delivery ? (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm">
              <p className="font-semibold text-emerald-900">Parto registrato</p>
              <p>Modalità: {humanize(data.delivery.mode)} · {formatDateTime(data.delivery.delivered_at)}</p>
              <p>Neonati: {(data.delivery.newborns ?? []).length}</p>
            </div>
          ) : null}

          <ActionDialog
            open={visitOpen}
            title="Nuova visita ostetrica"
            fields={[
              { name: "visited_at", label: "Data", type: "date", defaultValue: todayIso() },
              { name: "gestational_week", label: "Settimana di gravidanza", type: "number" },
              { name: "weight_kg", label: "Peso (kg)", type: "number", step: "0.1" },
              { name: "pa_systolic", label: "PA sistolica", type: "number" },
              { name: "pa_diastolic", label: "PA diastolica", type: "number" },
              { name: "findings", label: "Reperti", type: "textarea", rows: 3, full: true },
              { name: "risk_level", label: "Livello di rischio", type: "select", options: ["LOW", "MEDIUM", "HIGH"] },
            ]}
            submitLabel="Registra visita"
            onClose={() => setVisitOpen(false)}
            onSubmit={async (payload) => {
              await api.post(`/maternal/pregnancies/${pregnancyId}/visits`, payload);
              reload();
            }}
          />

          <ActionDialog
            open={deliveryOpen}
            title="Registra parto"
            fields={[
              { name: "mode", label: "Modalità", type: "select", required: true, options: ["VAGINAL", "OPERATIVE", "CESAREAN", "OTHER"].map((value) => ({ value, label: humanize(value) })) },
              { name: "delivered_at", label: "Data e ora", type: "datetime" },
              { name: "gestational_week", label: "Settimana", type: "number" },
              { name: "complications", label: "Complicanze", type: "textarea", rows: 2, full: true },
              { name: "newborns", label: "Neonati (JSON)", type: "json", rows: 3, full: true, placeholder: '[{ "sex": "M", "weight_g": 3200, "apgar_1": 9 }]' },
            ]}
            submitLabel="Registra parto"
            size="lg"
            onClose={() => setDeliveryOpen(false)}
            onSubmit={async (payload) => {
              await api.post(`/maternal/pregnancies/${pregnancyId}/delivery`, payload);
              reload();
            }}
          />
        </div>
      )}
    </Modal>
  );
}

export default function MaternalPage() {
  const [tab, setTab] = useState("pregnancies");
  const [pregnancyId, setPregnancyId] = useState("");
  const [openPregnancy, setOpenPregnancy] = useState(null);
  const [pregnancyOpen, setPregnancyOpen] = useState(false);
  const [patient, setPatient] = useState(null);
  const [vaccinationPatient, setVaccinationPatient] = useState(null);
  const [vaccinationOpen, setVaccinationOpen] = useState(false);
  const [vaccineOpen, setVaccineOpen] = useState(false);

  const vaccines = useList("/vaccines", { limit: 100, enabled: tab === "vaccines" || tab === "vaccinations" });
  const due = useList("/vaccinations/due", { params: { within_days: 60 }, limit: 50, enabled: tab === "due" });
  const vaccinations = useList("/vaccinations", {
    params: { patient_id: vaccinationPatient?.id },
    limit: 50,
    enabled: Boolean(vaccinationPatient),
  });

  return (
    <div>
      <PageHeader
        title="Materno-infantile e vaccinazioni"
        description="Percorso nascita, visite ostetriche, parto e calendario vaccinale."
        actions={<Button onClick={() => setPregnancyOpen(true)}>Nuova gravidanza</Button>}
      />

      <Tabs
        tabs={[
          { id: "pregnancies", label: "Gravidanze" },
          { id: "vaccinations", label: "Vaccinazioni" },
          { id: "due", label: "In scadenza" },
          { id: "vaccines", label: "Catalogo vaccini" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "pregnancies" ? (
        <Card className="p-5">
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex-1">
              <label className="field-label" htmlFor="pregnancy-id">Apri gravidanza per ID</label>
              <input id="pregnancy-id" value={pregnancyId} onChange={(event) => setPregnancyId(event.target.value)} className="field-input" />
            </div>
            <Button variant="secondary" disabled={!pregnancyId.trim()} onClick={() => setOpenPregnancy(pregnancyId.trim())}>Apri</Button>
            <Button onClick={() => setPregnancyOpen(true)}>Nuova gravidanza</Button>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Il backend non espone un elenco globale delle gravidanze: si aprono per ID o si creano
            dal paziente.
          </p>
        </Card>
      ) : null}

      {tab === "vaccinations" ? (
        <Card className="p-5">
          <PatientSearchInput selected={vaccinationPatient} onSelect={setVaccinationPatient} label="Paziente" />
          {vaccinationPatient ? (
            <>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button onClick={() => setVaccinationOpen(true)}>Registra somministrazione</Button>
                <Button
                  variant="secondary"
                  onClick={() =>
                    downloadFile(
                      `/vaccinations/certificate/${vaccinationPatient.id}`,
                      `certificato-vaccinale-${vaccinationPatient.chart_number}.pdf`,
                    )
                  }
                >
                  Certificato vaccinale
                </Button>
              </div>
              <div className="mt-3">
                <DataTable
                  dense
                  columns={[
                    { key: "vaccine_code", label: "Vaccino" },
                    { key: "dose_number", label: "Dose" },
                    { key: "administered_on", label: "Data", render: (row) => formatDate(row.administered_on) },
                    { key: "lot_number", label: "Lotto" },
                    { key: "site", label: "Sede" },
                  ]}
                  rows={vaccinations.items}
                  loading={vaccinations.loading}
                  error={vaccinations.error}
                  emptyTitle="Nessuna vaccinazione"
                />
              </div>
            </>
          ) : (
            <p className="mt-3 text-sm text-slate-500">Seleziona un paziente per vedere le vaccinazioni.</p>
          )}
        </Card>
      ) : null}

      {tab === "due" ? (
        <Card>
          <DataTable
            columns={[
              { key: "patient_id", label: "Paziente", render: (row) => `${row.last_name ?? ""} ${row.first_name ?? ""}`.trim() || row.chart_number },
              { key: "chart_number", label: "Cartella" },
              { key: "name_key", label: "Vaccino", render: (row) => humanize(row.name_key) },
              { key: "last_dose", label: "Ultima dose", render: (row) => formatDate(row.last_dose) },
              { key: "next_dose", label: "Prossima dose", render: (row) => formatDate(row.next_dose) },
              { key: "due_on", label: "Entro", render: (row) => formatDate(row.due_on) },
              { key: "overdue", label: "Stato", render: (row) => (row.overdue ? <Badge tone="danger">In ritardo</Badge> : <Badge tone="warning">In scadenza</Badge>) },
            ]}
            rows={due.items}
            loading={due.loading}
            error={due.error}
            emptyTitle="Nessuna vaccinazione in scadenza"
          />
        </Card>
      ) : null}

      {tab === "vaccines" ? (
        <Card>
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Catalogo vaccini</h2>
            <Button onClick={() => setVaccineOpen(true)}>Nuovo vaccino</Button>
          </div>
          <DataTable
            columns={[
              { key: "code", label: "Codice" },
              { key: "name_key", label: "Vaccino", render: (row) => humanize(row.name_key) },
              { key: "doses_required", label: "Dosi" },
              { key: "interval_days", label: "Intervallo (giorni)" },
              { key: "active", label: "Attivo", render: (row) => (row.active ? "Sì" : "No") },
            ]}
            rows={vaccines.items}
            loading={vaccines.loading}
            error={vaccines.error}
            emptyTitle="Nessun vaccino"
          />
        </Card>
      ) : null}

      <ActionDialog
        open={pregnancyOpen}
        title="Nuova gravidanza"
        fields={[
          { name: "lmp", label: "Ultima mestruazione", type: "date" },
          { name: "edd", label: "Parto previsto", type: "date" },
          { name: "gravida", label: "Gravidanze", type: "number" },
          { name: "para", label: "Parti", type: "number" },
          { name: "risk_level", label: "Rischio", type: "select", defaultValue: "LOW", options: ["LOW", "MEDIUM", "HIGH"] },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Apri gravidanza"
        onClose={() => { setPregnancyOpen(false); setPatient(null); }}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare la paziente.");
          const created = await api.post("/maternal/pregnancies", { ...payload, patient_id: patient.id });
          setPregnancyOpen(false);
          setPatient(null);
          setOpenPregnancy(created.pregnancy?.id ?? created.id);
        }}
      >
        <PatientSearchInput selected={patient} onSelect={setPatient} label="Paziente" />
      </ActionDialog>

      <ActionDialog
        open={vaccinationOpen}
        title="Registra somministrazione"
        fields={[
          { name: "vaccine_id", label: "Vaccino", type: "select", required: true, options: vaccines.items.map((vaccine) => ({ value: vaccine.id, label: `${vaccine.code} · ${humanize(vaccine.name_key)}` })) },
          { name: "dose_number", label: "Dose", type: "number", defaultValue: 1 },
          { name: "administered_on", label: "Data", type: "date", defaultValue: todayIso() },
          { name: "lot_number", label: "Lotto" },
          { name: "site", label: "Sede di inoculo" },
          { name: "notes", label: "Note", type: "textarea", rows: 2, full: true },
        ]}
        submitLabel="Registra"
        onClose={() => setVaccinationOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/vaccinations", { ...payload, patient_id: vaccinationPatient.id });
          vaccinations.reload();
        }}
      />

      <ActionDialog
        open={vaccineOpen}
        title="Nuovo vaccino"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name_key", label: "Nome" },
          { name: "doses_required", label: "Dosi richieste", type: "number", defaultValue: 1 },
          { name: "interval_days", label: "Intervallo (giorni)", type: "number" },
          { name: "active", label: "Attivo", type: "checkbox", defaultValue: true, checkboxLabel: "Disponibile" },
        ]}
        submitLabel="Crea vaccino"
        onClose={() => setVaccineOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/vaccines", payload);
          vaccines.reload();
        }}
      />

      {openPregnancy ? (
        <PregnancyDetail pregnancyId={openPregnancy} onClose={() => setOpenPregnancy(null)} />
      ) : null}
    </div>
  );
}
