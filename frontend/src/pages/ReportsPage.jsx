// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import ReportExtras from "../components/ReportExtras.jsx";
import { Alert, Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, describeError, request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { REPORT_STATUS } from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

const KINDS = ["RADIOLOGY", "LABORATORY", "OUTPATIENT", "ER", "DISCHARGE", "SURGERY", "GENERAL"];

function ReportDetail({ reportId, onClose, onChanged }) {
  const [signOpen, setSignOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [addendumOpen, setAddendumOpen] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [extras, setExtras] = useState({ appointments: [], drugs: [] });
  const [savingExtras, setSavingExtras] = useState(false);

  const { data, loading, error, reload } = useAsync(
    () => request(`/reports/${reportId}`),
    [reportId],
  );

  const report = data?.report;
  const version = data?.current_version;
  const status = version?.status ?? report?.status;
  const mirrored = Boolean(report?.source_type);
  const sourceLink =
    report?.source_type === "radiology_report"
      ? { to: "/radiologia", label: "Apri Radiologia" }
      : report?.source_type === "er_closure"
        ? { to: "/pronto-soccorso", label: "Apri Pronto soccorso" }
        : null;

  useEffect(() => {
    setExtras({
      appointments: Array.isArray(version?.content?.appointments)
        ? version.content.appointments
        : [],
      drugs: Array.isArray(version?.content?.drugs) ? version.content.drugs : [],
    });
  }, [version?.id]);

  async function saveExtras() {
    setActionError(null);
    setSavingExtras(true);
    try {
      await api.patch(`/reports/${reportId}/versions/${version.version_no}`, {
        content: {
          ...(version.content ?? {}),
          appointments: (extras.appointments ?? []).filter((item) =>
            String(item.description ?? "").trim(),
          ),
          drugs: extras.drugs ?? [],
        },
      });
      reload();
      onChanged?.();
    } catch (caught) {
      setActionError(caught);
    } finally {
      setSavingExtras(false);
    }
  }

  async function run(path, body) {
    setActionError(null);
    try {
      await api.post(path, body);
      reload();
      onChanged?.();
    } catch (caught) {
      setActionError(caught);
    }
  }

  return (
    <Modal
      open
      size="xl"
      title={`Referto ${report?.kind ? humanize(report.kind) : ""} · ${report?.patient_name ?? ""}`}
      description={report ? `Cartella ${report.chart_number} · creato ${formatDateTime(report.created_at)}` : undefined}
      onClose={onClose}
      footer={
        <div className="flex w-full flex-wrap items-center gap-2">
          <Badge tone={status === "SIGNED" ? "success" : status === "CANCELLED" ? "danger" : "neutral"}>
            {REPORT_STATUS[status]?.label ?? humanize(status)}
          </Badge>
          {version ? (
            <Button
              variant="secondary"
              onClick={() => downloadFile(`/reports/${reportId}/versions/${version.version_no}/pdf`, "referto.pdf")}
            >
              Scarica PDF
            </Button>
          ) : null}
          {mirrored && sourceLink ? (
            <Link to={sourceLink.to} className="btn btn-secondary">
              {sourceLink.label}
            </Link>
          ) : null}
          {!mirrored && version && ["DRAFT"].includes(status) ? (
            <Button variant="secondary" onClick={() => run(`/reports/${reportId}/versions/${version.version_no}/submit`, {})}>
              Invia in validazione
            </Button>
          ) : null}
          {!mirrored && version && ["IN_VALIDATION", "DRAFT"].includes(status) ? (
            <Button variant="secondary" onClick={() => run(`/reports/${reportId}/versions/${version.version_no}/validate`, {})}>
              Valida
            </Button>
          ) : null}
          {!mirrored && version && status !== "SIGNED" && status !== "CANCELLED" ? (
            <Button onClick={() => setSignOpen(true)}>Firma</Button>
          ) : null}
          {!mirrored && version && status === "SIGNED" ? (
            <Button variant="secondary" onClick={() => setAddendumOpen(true)}>Addendum</Button>
          ) : null}
          {!mirrored && version && status !== "CANCELLED" ? (
            <Button variant="secondary" onClick={() => setCancelOpen(true)}>Annulla</Button>
          ) : null}
        </div>
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : (
        <div className="space-y-4">
          {mirrored ? (
            <Alert tone="info">
              Questo referto arriva da {" "}
              {report?.source_type === "radiology_report" ? "Radiologia" : "Pronto soccorso"}.
              Firma, addendum e annullamento si fanno dalla scheda di origine: qui è
              consultabile in sola lettura.
            </Alert>
          ) : null}
          <dl className="grid gap-3 sm:grid-cols-3">
            <div><dt className="text-[11px] uppercase text-slate-500">Diagnosi</dt><dd className="text-sm">{version?.diagnosis ?? "—"}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">ICD-10</dt><dd className="text-sm">{version?.icd10_code ?? "—"}</dd></div>
            <div><dt className="text-[11px] uppercase text-slate-500">Versione</dt><dd className="text-sm">{version?.version_no ?? "—"}</dd></div>
          </dl>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Testo del referto</p>
            <p className="whitespace-pre-wrap text-sm text-slate-800">
              {version?.plain_text ?? (version?.content ? JSON.stringify(version.content, null, 2) : "Nessun contenuto.")}
            </p>
          </div>
          {actionError ? (
            <Alert tone="error">{describeError(actionError)}</Alert>
          ) : null}
          <ReportExtras
            value={extras}
            onChange={setExtras}
            disabled={status !== "DRAFT" || mirrored}
          />
          {status === "DRAFT" && !mirrored ? (
            <div className="flex justify-end">
              <Button onClick={saveExtras} disabled={savingExtras}>
                {savingExtras ? "Salvataggio…" : "Salva appuntamenti e farmaci"}
              </Button>
            </div>
          ) : null}
          {data?.signature ? (
            <p className="text-xs text-slate-500">
              Firmato il {formatDateTime(data.signature.signed_at)} con metodo {data.signature.signature_method}.
            </p>
          ) : null}
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Versioni</h3>
            <DataTable
              dense
              columns={[
                { key: "version_no", label: "N." },
                { key: "status", label: "Stato", render: (row) => REPORT_STATUS[row.status]?.label ?? humanize(row.status) },
                { key: "diagnosis", label: "Diagnosi" },
                { key: "created_at", label: "Creata", render: (row) => formatDateTime(row.created_at) },
                {
                  key: "pdf",
                  label: "",
                  align: "right",
                  render: (row) => (
                    <button
                      type="button"
                      className="text-xs font-semibold text-teal-700 hover:underline"
                      onClick={() => downloadFile(`/reports/${reportId}/versions/${row.version_no}/pdf`, "referto.pdf")}
                    >
                      PDF
                    </button>
                  ),
                },
              ]}
              rows={data?.versions ?? []}
              emptyTitle="Nessuna versione"
            />
          </div>
        </div>
      )}

      <ActionDialog
        open={signOpen}
        title="Firma del referto"
        fields={[
          {
            name: "signature_method",
            label: "Metodo di firma",
            type: "select",
            required: true,
            defaultValue: "SIMPLE",
            options: [
              ["SIMPLE", "Firma semplice"],
              ["OTP", "Firma con OTP"],
              ["FEA", "Firma elettronica avanzata"],
            ].map(([value, label]) => ({ value, label })),
          },
        ]}
        submitLabel="Firma referto"
        onClose={() => setSignOpen(false)}
        onSubmit={async (payload) => {
          await run(`/reports/${reportId}/versions/${version.version_no}/sign`, payload);
        }}
      />

      <ActionDialog
        open={cancelOpen}
        title="Annulla referto"
        fields={[{ name: "reason", label: "Motivo", type: "textarea", required: true, rows: 3, full: true }]}
        submitLabel="Annulla referto"
        onClose={() => setCancelOpen(false)}
        onSubmit={async (payload) => {
          await run(`/reports/${reportId}/versions/${version.version_no}/cancel`, payload);
        }}
      />

      <ActionDialog
        open={addendumOpen}
        title="Addendum al referto"
        fields={[
          { name: "reason", label: "Motivo dell'addendum", required: true, full: true },
          { name: "plain_text", label: "Testo dell'addendum", type: "textarea", rows: 5, full: true },
          { name: "diagnosis", label: "Diagnosi aggiornata", full: true },
          { name: "icd10_code", label: "Codice ICD-10" },
        ]}
        submitLabel="Crea addendum"
        size="lg"
        onClose={() => setAddendumOpen(false)}
        onSubmit={async (payload) => {
          await run(`/reports/${reportId}/versions/${version.version_no}/addendum`, payload);
        }}
      />
    </Modal>
  );
}

export default function ReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [status, setStatus] = useState("");
  const [kind, setKind] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [patient, setPatient] = useState(null);
  const [openId, setOpenId] = useState(null);

  // Apertura diretta dalla cartella paziente: /referti?open=<id>.
  const requestedOpen = searchParams.get("open");
  useEffect(() => {
    if (requestedOpen) setOpenId(requestedOpen);
  }, [requestedOpen]);

  function closeDetail() {
    setOpenId(null);
    if (requestedOpen) {
      const next = new URLSearchParams(searchParams);
      next.delete("open");
      setSearchParams(next, { replace: true });
    }
  }
  const [createExtras, setCreateExtras] = useState({ appointments: [], drugs: [] });

  const reports = useList("/reports", { params: { status, kind }, limit: 40 });
  const templates = useAsync(() => request("/reports/templates"), []);

  return (
    <div>
      <PageHeader
        title="Referti"
        description="Referti strutturati con versioni, firma, addendum e PDF."
        actions={<Button onClick={() => setCreateOpen(true)}>Nuovo referto</Button>}
      />

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
          <select value={status} onChange={(event) => setStatus(event.target.value)} className="field-input w-auto">
            <option value="">Tutti gli stati</option>
            {Object.entries(REPORT_STATUS).map(([value, info]) => (
              <option key={value} value={value}>{info.label}</option>
            ))}
          </select>
          <select value={kind} onChange={(event) => setKind(event.target.value)} className="field-input w-auto">
            <option value="">Tutti i tipi</option>
            {KINDS.map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
          </select>
          <Badge tone="neutral">{reports.items.length} referti</Badge>
        </div>
        <DataTable
          columns={[
            { key: "patient_name", label: "Paziente", render: (row) => <span className="font-medium text-slate-900">{row.patient_name}</span> },
            { key: "chart_number", label: "Cartella", render: (row) => <span className="font-mono text-xs">{row.chart_number}</span> },
            { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
            { key: "status", label: "Stato", render: (row) => <span className={`rounded-full px-2 py-0.5 text-xs ring-1 ring-inset ${REPORT_STATUS[row.status]?.tone ?? ""}`}>{REPORT_STATUS[row.status]?.label ?? humanize(row.status)}</span> },
            { key: "diagnosis", label: "Diagnosi" },
            { key: "version_no", label: "Ver." },
            { key: "created_at", label: "Creato", render: (row) => formatDateTime(row.created_at) },
          ]}
          rows={reports.items}
          loading={reports.loading}
          error={reports.error}
          onRowClick={(row) => setOpenId(row.id)}
          emptyTitle="Nessun referto"
        />
      </Card>

      <ActionDialog
        open={createOpen}
        title="Nuovo referto"
        fields={[
          { name: "kind", label: "Tipo di referto", type: "select", defaultValue: "GENERAL", options: KINDS.map((value) => ({ value, label: humanize(value) })) },
          { name: "template_id", label: "Modello", type: "select", options: (templates.data ?? []).map((template) => ({ value: template.id, label: `${template.code} · ${humanize(template.name_key)}` })) },
          { name: "diagnosis", label: "Diagnosi", full: true },
          { name: "icd10_code", label: "Codice ICD-10" },
          { name: "encounter_id", label: "Ricovero / accesso (ID)" },
          { name: "plain_text", label: "Testo del referto", type: "textarea", rows: 6, full: true },
        ]}
        submitLabel="Crea referto"
        size="lg"
        onClose={() => {
          setCreateOpen(false);
          setPatient(null);
          setCreateExtras({ appointments: [], drugs: [] });
        }}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare il paziente.");
          const appointments = (createExtras.appointments ?? []).filter((item) =>
            String(item.description ?? "").trim(),
          );
          const drugs = createExtras.drugs ?? [];
          const content = {};
          if (appointments.length) content.appointments = appointments;
          if (drugs.length) content.drugs = drugs;
          const created = await api.post("/reports", {
            ...payload,
            patient_id: patient.id,
            ...(Object.keys(content).length ? { content } : {}),
          });
          reports.reload();
          setCreateOpen(false);
          setPatient(null);
          setCreateExtras({ appointments: [], drugs: [] });
          setOpenId(created.id);
        }}
      >
        <div className="space-y-4">
          <PatientSearchInput selected={patient} onSelect={setPatient} />
          <ReportExtras value={createExtras} onChange={setCreateExtras} />
        </div>
      </ActionDialog>

      {openId ? (
        <ReportDetail
          reportId={openId}
          onClose={closeDetail}
          onChanged={reports.reload}
        />
      ) : null}

      <p className="mt-4 text-xs text-slate-500">
        I referti sono richiamabili anche dalla cartella paziente.{" "}
        <Link to="/pazienti" className="font-semibold text-teal-700 hover:underline">Vai ai pazienti</Link>
      </p>
    </div>
  );
}
