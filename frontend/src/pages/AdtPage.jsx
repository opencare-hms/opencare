// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import Tabs from "../components/Tabs.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { formatDateTime, formatNumber, humanize } from "../lib/format.js";
import {
  ADMISSION_STATE,
  ADMISSION_TYPES,
  BED_STATUS,
  TRIAGE,
  label,
  tone,
} from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

function bedList(room) {
  return room?.beds ?? room?.bed_list ?? [];
}

function NewAdmissionDialog({ open, onClose, departments, board, selectedPatient, onSelectPatient }) {
  const [step, setStep] = useState(1);
  const [patient, setPatient] = useState(selectedPatient ?? null);
  const [departmentId, setDepartmentId] = useState("");
  const [bedId, setBedId] = useState("");
  const [admissionType, setAdmissionType] = useState("ORDINARY");
  const [erAccessId, setErAccessId] = useState("");
  const [erAccesses, setErAccesses] = useState([]);
  const [diagnosis, setDiagnosis] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (open) {
      setStep(1);
      setPatient(selectedPatient ?? null);
      setDepartmentId("");
      setBedId("");
      setAdmissionType("ORDINARY");
      setDiagnosis("");
      setErAccessId("");
      setError(null);
    }
  }, [open, selectedPatient]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    request("/er/accesses?open=true&limit=200")
      .then((page) => {
        if (!cancelled) setErAccesses(page?.items ?? []);
      })
      .catch(() => {
        if (!cancelled) setErAccesses([]);
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  const patientAccesses = useMemo(
    () => erAccesses.filter((access) => access.patient_id === patient?.id),
    [erAccesses, patient?.id],
  );

  useEffect(() => {
    setErAccessId((current) => {
      if (patientAccesses.some((access) => access.id === current)) return current;
      return patientAccesses.length === 1 ? patientAccesses[0].id : "";
    });
  }, [patientAccesses]);

  const department = board.find((dept) => dept.id === departmentId);
  const freeBeds = (department?.rooms ?? []).flatMap((room) =>
    bedList(room).filter((bed) => bed.status === "FREE"),
  );

  function next() {
    setError(null);
    if (step === 1 && !patient) {
      setError(new Error("Scegliere il paziente per continuare."));
      return;
    }
    if (step === 2 && !departmentId) {
      setError(new Error("Scegliere il reparto di ricovero."));
      return;
    }
    if (step === 3 && admissionType === "FROM_ER" && !erAccessId) {
      setError(new Error("Scegliere l'accesso in pronto soccorso da cui origina il ricovero."));
      return;
    }
    setStep((current) => Math.min(4, current + 1));
  }

  async function submit(event) {
    event.preventDefault();
    setError(null);
    if (!patient) {
      setError(new Error("Selezionare un paziente."));
      return;
    }
    if (!departmentId) {
      setError(new Error("Selezionare il reparto di ricovero."));
      return;
    }
    if (admissionType === "FROM_ER" && !erAccessId) {
      setError(new Error("Selezionare l'accesso in pronto soccorso da cui origina il ricovero."));
      return;
    }
    setBusy(true);
    try {
      const created = await api.post("/adt/admissions", {
        patient_id: patient.id,
        department_id: departmentId,
        admission_type: admissionType,
        ...(erAccessId ? { er_access_id: erAccessId } : {}),
        ...(bedId ? { bed_id: bedId } : {}),
        ...(diagnosis ? { admitting_diagnosis: diagnosis } : {}),
      });
      onClose(created);
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      title="Nuovo ricovero"
      description="Percorso guidato: paziente, reparto e letto, tipo di ricovero, conferma."
      size="lg"
      onClose={busy ? () => {} : onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          {step > 1 ? (
            <Button
              variant="secondary"
              onClick={() => setStep((current) => Math.max(1, current - 1))}
              disabled={busy}
            >
              Indietro
            </Button>
          ) : null}
          {step < 4 ? (
            <Button onClick={next} disabled={busy}>
              Avanti
            </Button>
          ) : (
            <Button type="submit" form="new-admission" disabled={busy}>
              {busy ? "Registrazione…" : "Registra ricovero"}
            </Button>
          )}
        </>
      }
    >
      <form id="new-admission" onSubmit={submit} className="space-y-3">
        <ol className="flex flex-wrap gap-2 text-xs">
          {[
            [1, "Paziente"],
            [2, "Reparto e letto"],
            [3, "Tipo e diagnosi"],
            [4, "Conferma"],
          ].map(([number, text]) => (
            <li
              key={number}
              className={`rounded-full px-2.5 py-1 font-medium ${
                step === number
                  ? "bg-teal-600 text-white"
                  : step > number
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-slate-100 text-slate-500"
              }`}
            >
              {number}. {text}
            </li>
          ))}
        </ol>

        {step === 1 ? (
          <div className="space-y-2">
            <PatientSearchInput selected={patient} onSelect={setPatient} />
            <p className="text-xs text-slate-500">
              Cercare il paziente per cognome, nome o numero di cartella.
            </p>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="field-label" htmlFor="dept">
                Reparto <span className="text-rose-600">*</span>
              </label>
              <select
                id="dept"
                value={departmentId}
                onChange={(event) => {
                  setDepartmentId(event.target.value);
                  setBedId("");
                }}
                className="field-input"
              >
                <option value="">—</option>
                {departments.map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="field-label" htmlFor="bed">
                Letto
              </label>
              <select
                id="bed"
                value={bedId}
                onChange={(event) => setBedId(event.target.value)}
                className="field-input"
                disabled={!departmentId}
              >
                <option value="">Assegnazione successiva</option>
                {freeBeds.map((bed) => (
                  <option key={bed.id} value={bed.id}>
                    {bed.code}
                    {bed.isolation_capable ? " · isolamento" : ""}
                  </option>
                ))}
              </select>
              {departmentId && !freeBeds.length ? (
                <p className="mt-1 text-xs text-amber-700">
                  Nessun letto libero in questo reparto: il ricovero verrà registrato senza letto.
                </p>
              ) : null}
            </div>
          </div>
        ) : null}

        {step === 3 ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="field-label" htmlFor="type">
                Tipo di ricovero
              </label>
              <select
                id="type"
                value={admissionType}
                onChange={(event) => setAdmissionType(event.target.value)}
                className="field-input"
              >
                {Object.entries(ADMISSION_TYPES).map(([value, text]) => (
                  <option key={value} value={value}>
                    {text}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="field-label" htmlFor="diagnosis">
                Diagnosi d'ingresso
              </label>
              <input
                id="diagnosis"
                value={diagnosis}
                onChange={(event) => setDiagnosis(event.target.value)}
                className="field-input"
              />
            </div>
            {admissionType === "FROM_ER" ? (
              <div className="sm:col-span-2">
                <label className="field-label" htmlFor="er-access">
                  Accesso in pronto soccorso <span className="text-rose-600">*</span>
                </label>
                <select
                  id="er-access"
                  value={erAccessId}
                  onChange={(event) => setErAccessId(event.target.value)}
                  className="field-input"
                  disabled={!patient}
                >
                  <option value="">—</option>
                  {patientAccesses.map((access) => (
                    <option key={access.id} value={access.id}>
                      {access.access_number} · {formatDateTime(access.registered_at)}
                      {access.triage_code
                        ? ` · ${label(TRIAGE, access.triage_code)}`
                        : " · non triagiato"}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-xs text-slate-500">
                  {!patient
                    ? "Scegliere prima il paziente."
                    : patientAccesses.length
                      ? "Solo gli accessi PS aperti di questo paziente."
                      : "Nessun accesso in pronto soccorso aperto per questo paziente."}
                </p>
              </div>
            ) : null}
          </div>
        ) : null}

        {step === 4 ? (
          <dl className="grid gap-2 rounded-lg bg-slate-50 p-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-[11px] uppercase text-slate-500">Paziente</dt>
              <dd>
                {patient ? `${patient.last_name ?? ""} ${patient.first_name ?? ""}`.trim() : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase text-slate-500">Cartella</dt>
              <dd>{patient?.chart_number ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase text-slate-500">Reparto e letto</dt>
              <dd>
                {department?.name ?? "—"}
                {bedId
                  ? ` · letto ${freeBeds.find((bed) => bed.id === bedId)?.code ?? ""}`
                  : " · senza letto"}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase text-slate-500">Tipo</dt>
              <dd>{ADMISSION_TYPES[admissionType] ?? admissionType}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-[11px] uppercase text-slate-500">Diagnosi d'ingresso</dt>
              <dd>{diagnosis || "—"}</dd>
            </div>
          </dl>
        ) : null}

        {error ? <ErrorAlert error={error} /> : null}
      </form>
    </Modal>
  );
}

export default function AdtPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tab, setTab] = useState("board");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [activeOnly, setActiveOnly] = useState(true);
  const [newOpen, setNewOpen] = useState(searchParams.get("nuovo") === "1");
  const [preselected, setPreselected] = useState(null);
  const [bedDialog, setBedDialog] = useState(null);

  const boardState = useAsync(() => request("/adt/board"), []);
  const departmentsState = useAsync(() => request("/reference/departments"), []);
  const admissions = useList("/adt/admissions", {
    params: { department_id: departmentFilter, active_only: activeOnly },
    limit: 40,
    enabled: tab === "admissions",
  });

  useEffect(() => {
    const patientId = searchParams.get("patient");
    if (!patientId) return;
    request(`/patients/${patientId}`)
      .then(setPreselected)
      .catch(() => {});
  }, [searchParams]);

  const board = boardState.data ?? [];
  const departments = departmentsState.data ?? [];
  const totals = useMemo(() => {
    const total = board.reduce((sum, dept) => sum + (dept.total_beds ?? 0), 0);
    const occupied = board.reduce((sum, dept) => sum + (dept.occupied_beds ?? 0), 0);
    const blocked = board.reduce((sum, dept) => sum + (dept.blocked_beds ?? 0), 0);
    return { total, occupied, blocked, free: Math.max(0, total - occupied - blocked) };
  }, [board]);

  function closeNew() {
    setNewOpen(false);
    setPreselected(null);
    const next = new URLSearchParams(searchParams);
    next.delete("nuovo");
    next.delete("patient");
    setSearchParams(next, { replace: true });
  }

  const admissionColumns = [
    {
      key: "patient_name",
      label: "Paziente",
      render: (row) => (
        <Link
          to={`/pazienti/${row.patient_id}`}
          onClick={(event) => event.stopPropagation()}
          className="font-medium text-slate-900 hover:text-teal-700"
        >
          {row.patient_name}
        </Link>
      ),
    },
    { key: "chart_number", label: "Cartella", render: (row) => <span className="font-mono text-xs">{row.chart_number}</span> },
    { key: "department_name", label: "Reparto" },
    { key: "bed_code", label: "Letto" },
    {
      key: "state",
      label: "Stato",
      render: (row) => (
        <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tone(ADMISSION_STATE, row.state)}`}>
          {label(ADMISSION_STATE, row.state)}
        </span>
      ),
    },
    {
      key: "admitted_at",
      label: "Ricovero",
      render: (row) => formatDateTime(row.admitted_at),
    },
    {
      key: "los_days",
      label: "Degenza",
      render: (row) => (row.los_days !== null && row.los_days !== undefined ? `${row.los_days} gg` : "—"),
    },
    {
      key: "sdo_status",
      label: "SDO",
      render: (row) => (row.sdo_ready ? <Badge tone="success">Pronta</Badge> : humanize(row.sdo_status)),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Ricoveri e degenze"
        description="Situazione dei letti per reparto e registro dei ricoveri."
        actions={
          <Button onClick={() => setNewOpen(true)}>Nuovo ricovero</Button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Letti totali" value={formatNumber(totals.total)} />
        <StatCard label="Occupati" value={formatNumber(totals.occupied)} hint={`${totals.free} liberi`} />
        <StatCard label="Bloccati" value={formatNumber(totals.blocked)} tone={totals.blocked ? "warning" : "default"} />
        <StatCard label="Reparti" value={board.length} hint="Con letti configurati" />
      </div>

      <div className="mt-5">
        <Tabs
          tabs={[
            { id: "board", label: "Board letti" },
            { id: "admissions", label: "Ricoveri" },
          ]}
          value={tab}
          onChange={setTab}
        />
      </div>

      {tab === "board" ? (
        boardState.loading && !board.length ? (
          <Card>
            <LoadingBlock label="Caricamento board…" />
          </Card>
        ) : boardState.error ? (
          <Card className="p-5">
            <ErrorAlert error={boardState.error} />
          </Card>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
            {board.map((dept) => {
              const rate = dept.total_beds ? dept.occupied_beds / dept.total_beds : 0;
              return (
                <Card key={dept.id} className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-slate-900">{dept.name}</h3>
                      <p className="text-xs text-slate-500">
                        {dept.kind ? humanize(dept.kind) : "Reparto"} · {dept.occupied_beds}/
                        {dept.total_beds} letti
                      </p>
                    </div>
                    <Badge tone={rate >= 0.9 ? "danger" : rate >= 0.75 ? "warning" : "success"}>
                      {Math.round(rate * 100)}%
                    </Badge>
                  </div>

                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full ${rate >= 0.9 ? "bg-rose-500" : rate >= 0.75 ? "bg-amber-500" : "bg-teal-500"}`}
                      style={{ width: `${Math.min(100, Math.round(rate * 100))}%` }}
                    />
                  </div>

                  <div className="mt-3 space-y-3">
                    {(dept.rooms ?? []).map((room) => (
                      <div key={room.id}>
                        <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-slate-500">
                          {room.name} ({bedList(room).length})
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {bedList(room).map((bed) => {
                            const status = BED_STATUS[bed.status] ?? BED_STATUS.FREE;
                            const occupant = bed.occupancy;
                            return (
                              <button
                                key={bed.id}
                                type="button"
                                onClick={() =>
                                  occupant?.admission_id
                                    ? navigate(`/ricoveri/${occupant.admission_id}`)
                                    : setBedDialog({ bed, department: dept })
                                }
                                title={
                                  occupant
                                    ? `${occupant.full_name ?? "Occupato"} · cartella ${occupant.chart_number ?? "—"}`
                                    : `${status.label}${bed.block_reason ? ` · ${bed.block_reason}` : ""}`
                                }
                                className={`flex min-w-[74px] flex-col rounded-md border px-2 py-1 text-left text-[11px] transition hover:shadow-sm ${
                                  bed.status === "OCCUPIED"
                                    ? "border-sky-200 bg-sky-50 text-sky-900"
                                    : bed.status === "BLOCKED"
                                      ? "border-rose-200 bg-rose-50 text-rose-800"
                                      : "border-emerald-200 bg-emerald-50 text-emerald-800"
                                }`}
                              >
                                <span className="font-semibold">{bed.code}</span>
                                <span className="truncate">
                                  {occupant ? occupant.full_name?.split(" ").slice(-1)[0] : status.label}
                                </span>
                              </button>
                            );
                          })}
                          {!bedList(room).length ? (
                            <span className="text-xs text-slate-400">Nessun letto</span>
                          ) : null}
                        </div>
                      </div>
                    ))}
                    {!(dept.rooms ?? []).length ? (
                      <p className="text-xs text-slate-400">
                        Nessuna stanza configurata per questo reparto.
                      </p>
                    ) : null}
                  </div>
                </Card>
              );
            })}
            {!board.length ? (
              <Card className="p-5 lg:col-span-2 xl:col-span-3">
                <p className="text-sm text-slate-500">
                  Nessun reparto configurato. Crea reparti, stanze e letti in Amministrazione.
                </p>
              </Card>
            ) : null}
          </div>
        )
      ) : null}

      {tab === "admissions" ? (
        <Card>
          <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
            <select
              value={departmentFilter}
              onChange={(event) => setDepartmentFilter(event.target.value)}
              className="field-input w-auto"
              aria-label="Filtra per reparto"
            >
              <option value="">Tutti i reparti</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(event) => setActiveOnly(event.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-teal-600"
              />
              Solo ricoveri in corso
            </label>
            <Badge tone="neutral">{admissions.items.length} ricoveri</Badge>
          </div>
          <DataTable
            columns={admissionColumns}
            rows={admissions.items}
            loading={admissions.loading}
            error={admissions.error}
            onRowClick={(row) => navigate(`/ricoveri/${row.id}`)}
            emptyTitle="Nessun ricovero"
            footer={
              admissions.hasMore ? (
                <button
                  type="button"
                  onClick={admissions.loadMore}
                  className="text-sm font-semibold text-teal-700 hover:underline"
                >
                  Carica altri
                </button>
              ) : null
            }
          />
        </Card>
      ) : null}

      <NewAdmissionDialog
        open={newOpen}
        departments={departments}
        board={board}
        selectedPatient={preselected}
        onSelectPatient={setPreselected}
        onClose={(created) => {
          closeNew();
          boardState.reload();
          if (created?.id) navigate(`/ricoveri/${created.id}`);
        }}
      />

      <ActionDialog
        open={Boolean(bedDialog)}
        title={
          bedDialog?.bed?.status === "BLOCKED"
            ? `Sblocca letto ${bedDialog?.bed?.code}`
            : `Blocca letto ${bedDialog?.bed?.code}`
        }
        description={
          bedDialog?.department
            ? `${bedDialog.department.name} · ${bedDialog.bed?.code}`
            : undefined
        }
        fields={
          bedDialog?.bed?.status === "BLOCKED"
            ? []
            : [
                {
                  name: "reason",
                  label: "Motivo del blocco",
                  required: true,
                  type: "textarea",
                  rows: 2,
                  full: true,
                },
              ]
        }
        submitLabel={bedDialog?.bed?.status === "BLOCKED" ? "Sblocca" : "Blocca letto"}
        onClose={() => setBedDialog(null)}
        onSubmit={async (payload) => {
          if (bedDialog.bed.status === "BLOCKED") {
            await api.del(`/adt/beds/${bedDialog.bed.id}/block`);
          } else {
            await api.post(`/adt/beds/${bedDialog.bed.id}/block`, payload);
          }
          setBedDialog(null);
          boardState.reload();
        }}
      />
    </div>
  );
}
