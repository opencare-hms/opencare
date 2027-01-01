// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, humanize, todayIso } from "../lib/format.js";
import { APPOINTMENT_STATUS, SLOT_STATUS } from "../lib/status.js";
import { useAsync } from "../lib/useList.js";

export default function OpdPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState("agenda");
  const [date, setDate] = useState(todayIso());
  const [clinicId, setClinicId] = useState("");
  const [clinicOpen, setClinicOpen] = useState(false);
  const [slotsOpen, setSlotsOpen] = useState(false);
  const [bookSlot, setBookSlot] = useState(null);
  const [patient, setPatient] = useState(null);

  const clinics = useAsync(() => request("/opd/clinics"), []);
  const agenda = useAsync(
    () => request(`/opd/agenda?date=${date}${clinicId ? `&clinic_id=${clinicId}` : ""}`),
    [date, clinicId],
  );
  const queue = useAsync(
    () => request(`/opd/queue?date=${date}${clinicId ? `&clinic_id=${clinicId}` : ""}`),
    [date, clinicId, tab],
  );

  return (
    <div>
      <PageHeader
        title="Ambulatorio e agenda"
        description="Agenda degli ambulatori, generazione slot, accettazione e coda."
        actions={
          <>
            <Button variant="secondary" onClick={() => setClinicOpen(true)}>
              Nuovo ambulatorio
            </Button>
            <Button onClick={() => setSlotsOpen(true)}>Genera slot</Button>
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <input
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
          className="field-input w-auto"
          aria-label="Data agenda"
        />
        <select
          value={clinicId}
          onChange={(event) => setClinicId(event.target.value)}
          className="field-input w-auto"
          aria-label="Ambulatorio"
        >
          <option value="">Tutti gli ambulatori</option>
          {(clinics.data ?? []).map((clinic) => (
            <option key={clinic.id} value={clinic.id}>
              {clinic.code} · {humanize(clinic.name_key)}
            </option>
          ))}
        </select>
        <Button variant="secondary" onClick={() => { agenda.reload(); queue.reload(); clinics.reload(); }}>
          Aggiorna
        </Button>
      </div>

      <Tabs
        tabs={[
          { id: "agenda", label: "Agenda" },
          { id: "queue", label: "Coda" },
          { id: "clinics", label: "Ambulatori" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "agenda" ? (
        <Card>
          {agenda.loading ? (
            <LoadingBlock />
          ) : agenda.error ? (
            <div className="p-5"><ErrorAlert error={agenda.error} /></div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    {["Orario", "Ambulatorio", "Paziente", "Stato slot", "Appuntamento", ""].map((h) => (
                      <th key={h} className="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(agenda.data ?? []).map((row) => (
                    <tr key={row.slot_id} className="hover:bg-slate-50">
                      <td className="px-4 py-2.5 font-mono text-xs text-slate-700">
                        {formatDateTime(row.starts_at).slice(-5)}–{formatDateTime(row.ends_at).slice(-5)}
                      </td>
                      <td className="px-4 py-2.5">
                        <p className="font-medium text-slate-800">{row.clinic_code}</p>
                        <p className="text-xs text-slate-500">{humanize(row.clinic_name_key)}</p>
                      </td>
                      <td className="px-4 py-2.5">
                        {row.patient_id ? (
                          <button
                            type="button"
                            onClick={() => navigate(`/pazienti/${row.patient_id}`)}
                            className="text-left text-sm font-medium text-slate-900 hover:text-teal-700"
                          >
                            {row.last_name} {row.first_name}
                            <span className="block text-xs text-slate-500">Cartella {row.chart_number}</span>
                          </button>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge tone={SLOT_STATUS[row.slot_status]?.tone.includes("emerald") ? "success" : "neutral"}>
                          {SLOT_STATUS[row.slot_status]?.label ?? humanize(row.slot_status)}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5">
                        {row.appointment_id ? (
                          <span className={`rounded px-2 py-0.5 text-xs ring-1 ring-inset ${APPOINTMENT_STATUS[row.appointment_status]?.tone ?? "bg-slate-100 text-slate-600"}`}>
                            {APPOINTMENT_STATUS[row.appointment_status]?.label ?? humanize(row.appointment_status)}
                          </span>
                        ) : (
                          <span className="text-xs text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        {row.slot_status === "FREE" ? (
                          <button
                            type="button"
                            onClick={() => { setBookSlot(row); setPatient(null); }}
                            className="text-xs font-semibold text-teal-700 hover:underline"
                          >
                            Prenota
                          </button>
                        ) : null}
                        {row.appointment_id && row.appointment_status === "SCHEDULED" ? (
                          <button
                            type="button"
                            onClick={async () => {
                              await api.post(`/opd/appointments/${row.appointment_id}/check-in`);
                              agenda.reload();
                              queue.reload();
                            }}
                            className="ml-3 text-xs font-semibold text-teal-700 hover:underline"
                          >
                            Accetta
                          </button>
                        ) : null}
                        {row.appointment_id && ["SCHEDULED", "CHECKED_IN"].includes(row.appointment_status) ? (
                          <button
                            type="button"
                            onClick={async () => {
                              const reason = window.prompt("Motivo dell'annullamento (almeno 10 caratteri):");
                              if (!reason) return;
                              if (reason.trim().length < 10) {
                                window.alert("Il motivo deve avere almeno 10 caratteri.");
                                return;
                              }
                              await api.patch(`/opd/appointments/${row.appointment_id}`, {
                                reason: reason.trim(),
                              });
                              agenda.reload();
                            }}
                            className="ml-3 text-xs font-semibold text-rose-700 hover:underline"
                          >
                            Annulla
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                  {!(agenda.data ?? []).length ? (
                    <tr><td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">Nessuno slot per il giorno selezionato.</td></tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : null}

      {tab === "queue" ? (
        <Card>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50">
                <tr>
                  {["Numero", "Paziente", "Ambulatorio", "Stato", "Emesso", "Chiamato"].map((h) => (
                    <th key={h} className="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(queue.data ?? []).map((row) => (
                  <tr key={row.id}>
                    <td className="px-4 py-2.5 font-mono text-xs">{row.number}</td>
                    <td className="px-4 py-2.5">{row.last_name} {row.first_name} <span className="text-xs text-slate-500">· {row.chart_number}</span></td>
                    <td className="px-4 py-2.5">{row.clinic_code}</td>
                    <td className="px-4 py-2.5">{humanize(row.status)}</td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">{formatDateTime(row.issued_at)}</td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">{row.called_at ? formatDateTime(row.called_at) : "—"}</td>
                  </tr>
                ))}
                {!(queue.data ?? []).length ? (
                  <tr><td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">Coda vuota.</td></tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}

      {tab === "clinics" ? (
        <Card>
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50">
              <tr>
                {["Codice", "Nome", "Specialità", "Durata slot", "Stato"].map((h) => (
                  <th key={h} className="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wide text-slate-500">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(clinics.data ?? []).map((clinic) => (
                <tr key={clinic.id}>
                  <td className="px-4 py-2.5 font-mono text-xs">{clinic.code}</td>
                  <td className="px-4 py-2.5 font-medium text-slate-800">{humanize(clinic.name_key)}</td>
                  <td className="px-4 py-2.5">{clinic.specialty ?? "—"}</td>
                  <td className="px-4 py-2.5">{clinic.slot_minutes} min</td>
                  <td className="px-4 py-2.5">{clinic.active ? <Badge tone="success">Attivo</Badge> : <Badge tone="neutral">Chiuso</Badge>}</td>
                </tr>
              ))}
              {!(clinics.data ?? []).length ? (
                <tr><td colSpan={5} className="px-4 py-10 text-center text-sm text-slate-500">Nessun ambulatorio configurato.</td></tr>
              ) : null}
            </tbody>
          </table>
        </Card>
      ) : null}

      <ActionDialog
        open={clinicOpen}
        title="Nuovo ambulatorio"
        fields={[
          { name: "code", label: "Codice", required: true, placeholder: "CARD" },
          { name: "name_key", label: "Nome", placeholder: "Cardiologia" },
          { name: "specialty", label: "Specialità" },
          { name: "slot_minutes", label: "Durata slot (minuti)", type: "number", defaultValue: 20 },
          { name: "active", label: "Attivo", type: "checkbox", defaultValue: true, checkboxLabel: "Ambulatorio attivo" },
        ]}
        submitLabel="Crea ambulatorio"
        onClose={() => setClinicOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/opd/clinics", payload);
          clinics.reload();
        }}
      />

      <ActionDialog
        open={slotsOpen}
        title="Genera slot"
        description="Crea gli slot liberi dell'ambulatorio per la data e la fascia indicate."
        fields={[
          {
            name: "clinic_id",
            label: "Ambulatorio",
            type: "select",
            required: true,
            options: (clinics.data ?? []).map((clinic) => ({
              value: clinic.id,
              label: `${clinic.code} · ${humanize(clinic.name_key)}`,
            })),
          },
          { name: "date", label: "Data", type: "date", required: true, defaultValue: date },
          { name: "start_time", label: "Dalle", type: "time", required: true, defaultValue: "08:00" },
          { name: "end_time", label: "Alle", type: "time", required: true, defaultValue: "13:00" },
          { name: "clinician_id", label: "Medico (username o ID utente)" },
        ]}
        submitLabel="Genera slot"
        onClose={() => setSlotsOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/opd/slots", payload);
          agenda.reload();
        }}
      />

      <ActionDialog
        open={Boolean(bookSlot)}
        title="Prenota appuntamento"
        description={bookSlot ? `${bookSlot.clinic_code} · ${formatDateTime(bookSlot.starts_at)}` : undefined}
        fields={[{ name: "reason", label: "Motivo della prenotazione", type: "textarea", rows: 2, full: true }]}
        submitLabel="Prenota"
        onClose={() => setBookSlot(null)}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare il paziente.");
          await api.post("/opd/appointments", {
            ...payload,
            slot_id: bookSlot.slot_id,
            patient_id: patient.id,
          });
          setBookSlot(null);
          agenda.reload();
        }}
      >
        <PatientSearchInput selected={patient} onSelect={setPatient} />
      </ActionDialog>
    </div>
  );
}
