// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import ActionDialog from "../components/ActionDialog.jsx";
import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader from "../components/PageHeader.jsx";
import PatientSearchInput from "../components/PatientSearchInput.jsx";
import { Badge, Button, Card, ErrorAlert, LoadingBlock } from "../components/ui.jsx";
import { api, request } from "../lib/api.js";
import { downloadFile } from "../lib/download.js";
import { formatDateTime, humanize } from "../lib/format.js";
import { DOCUMENT_STATUS } from "../lib/status.js";
import { useAsync, useList } from "../lib/useList.js";

const DOCUMENT_KINDS = [
  ["CONSENT", "Consenso"],
  ["DISCHARGE_LETTER", "Lettera di dimissione"],
  ["SICK_LEAVE", "Certificato di malattia"],
  ["REFERRAL", "Impegnativa"],
  ["TRANSFER", "Trasferimento"],
  ["OTHER", "Altro"],
];

function DocumentDetail({ documentId, onClose, onChanged }) {
  const [signOpen, setSignOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [versionOpen, setVersionOpen] = useState(false);

  const { data, loading, error, reload } = useAsync(
    () => request(`/documents/${documentId}`),
    [documentId],
  );

  const document = data?.document;
  const version = data?.current_version;
  const status = version?.status ?? document?.status;

  async function run(path, body) {
    await api.post(path, body);
    reload();
    onChanged?.();
  }

  return (
    <Modal
      open
      size="xl"
      title={`${document ? humanize(document.kind) : "Documento"}${document?.protocol_number ? ` · prot. ${document.protocol_number}` : ""}`}
      description={document ? `${document.patient_name} · cartella ${document.chart_number}` : undefined}
      onClose={onClose}
      footer={
        <div className="flex w-full flex-wrap items-center gap-2">
          <Badge tone={status === "SIGNED" ? "success" : status === "CANCELLED" ? "danger" : "neutral"}>
            {DOCUMENT_STATUS[status]?.label ?? humanize(status)}
          </Badge>
          {version ? (
            <Button variant="secondary" onClick={() => downloadFile(`/documents/${documentId}/pdf`, "documento.pdf")}>
              Scarica PDF
            </Button>
          ) : null}
          {version && ["DRAFT"].includes(status) ? (
            <Button variant="secondary" onClick={() => run(`/documents/${documentId}/issue`, {})}>Emetti</Button>
          ) : null}
          {version && status !== "SIGNED" && status !== "CANCELLED" ? (
            <Button onClick={() => setSignOpen(true)}>Firma</Button>
          ) : null}
          {version ? (
            <Button variant="secondary" onClick={() => setVersionOpen(true)}>Nuova versione</Button>
          ) : null}
          {status !== "CANCELLED" ? (
            <Button variant="secondary" onClick={() => setCancelOpen(true)}>Annulla</Button>
          ) : null}
        </div>
      }
    >
      {loading ? <LoadingBlock /> : error ? <ErrorAlert error={error} /> : (
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Contenuto</p>
            <p className="whitespace-pre-wrap text-sm text-slate-800">
              {version?.rendered_html
                ? version.rendered_html.replace(/<[^>]+>/g, " ")
                : version?.data
                  ? JSON.stringify(version.data, null, 2)
                  : "Nessun contenuto."}
            </p>
          </div>
          {data?.signature ? (
            <p className="text-xs text-slate-500">
              Firmato il {formatDateTime(data.signature.signed_at)} · hash {data.signature.document_hash?.slice(0, 16)}…
            </p>
          ) : null}
          <DataTable
            dense
            columns={[
              { key: "version_no", label: "Versione" },
              { key: "status", label: "Stato", render: (row) => DOCUMENT_STATUS[row.status]?.label ?? humanize(row.status) },
              { key: "created_at", label: "Creata", render: (row) => formatDateTime(row.created_at) },
              { key: "rectification_reason", label: "Motivo rettifica" },
            ]}
            rows={data?.versions ?? []}
            emptyTitle="Nessuna versione"
          />
        </div>
      )}

      <ActionDialog
        open={signOpen}
        title="Firma del documento"
        fields={[
          {
            name: "signature_method",
            label: "Metodo",
            type: "select",
            defaultValue: "SIMPLE",
            options: ["SIMPLE", "OTP", "FEA"].map((value) => ({ value, label: humanize(value) })),
          },
        ]}
        submitLabel="Firma"
        onClose={() => setSignOpen(false)}
        onSubmit={async (payload) => {
          await run(`/documents/${documentId}/sign`, payload);
        }}
      />

      <ActionDialog
        open={cancelOpen}
        title="Annulla documento"
        fields={[{ name: "reason", label: "Motivo", type: "textarea", required: true, rows: 3, full: true }]}
        submitLabel="Annulla documento"
        onClose={() => setCancelOpen(false)}
        onSubmit={async (payload) => {
          await run(`/documents/${documentId}/cancel`, payload);
        }}
      />

      <ActionDialog
        open={versionOpen}
        title="Nuova versione del documento"
        fields={[
          { name: "reason", label: "Motivo della rettifica", full: true },
          { name: "data", label: "Dati (JSON)", type: "json", rows: 6, full: true, defaultValue: "{}" },
        ]}
        submitLabel="Crea versione"
        size="lg"
        onClose={() => setVersionOpen(false)}
        onSubmit={async (payload) => {
          await run(`/documents/${documentId}/versions`, payload);
        }}
      />
    </Modal>
  );
}

export default function DocumentsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [status, setStatus] = useState("");
  const [kind, setKind] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [templateOpen, setTemplateOpen] = useState(false);
  const [patient, setPatient] = useState(null);
  const [openId, setOpenId] = useState(null);
  const [createValues, setCreateValues] = useState({});

  // Apertura diretta dalla cartella paziente: /documenti?open=<id>.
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

  const documents = useList("/documents", { params: { status, kind }, limit: 40 });
  const templates = useList("/document-templates", { limit: 100 });
  const catalog = useAsync(() => request("/documents/catalog"), []);

  // Variabili richieste dal modello selezionato: evita il JSON a mano.
  const selectedTemplate = templates.items.find(
    (template) => template.id === createValues.template_id,
  );
  const templateVars =
    (selectedTemplate?.versions ?? []).find((version) => version.published)
      ?.variables ??
    (selectedTemplate?.versions ?? [])[0]?.variables ??
    [];

  return (
    <div>
      <PageHeader
        title="Documenti e modulistica"
        description="Documenti generati dai modelli, con versioni immutabili, protocollo, firma e PDF."
        actions={
          <>
            <Button variant="secondary" onClick={() => setTemplateOpen(true)}>Nuovo modello</Button>
            <Button onClick={() => setCreateOpen(true)}>Emetti documento</Button>
          </>
        }
      />

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3">
          <select value={status} onChange={(event) => setStatus(event.target.value)} className="field-input w-auto">
            <option value="">Tutti gli stati</option>
            {Object.entries(DOCUMENT_STATUS).map(([value, info]) => (
              <option key={value} value={value}>{info.label}</option>
            ))}
          </select>
          <select value={kind} onChange={(event) => setKind(event.target.value)} className="field-input w-auto">
            <option value="">Tutti i tipi</option>
            {DOCUMENT_KINDS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <Badge tone="neutral">{documents.items.length} documenti</Badge>
          <Badge tone="neutral">{(catalog.data ?? []).length} modelli disponibili</Badge>
        </div>
        <DataTable
          columns={[
            { key: "patient_name", label: "Paziente", render: (row) => <span className="font-medium text-slate-900">{row.patient_name}</span> },
            { key: "kind", label: "Tipo", render: (row) => humanize(row.kind) },
            { key: "protocol_number", label: "Protocollo" },
            { key: "status", label: "Stato", render: (row) => <span className={`rounded-full px-2 py-0.5 text-xs ring-1 ring-inset ${DOCUMENT_STATUS[row.status]?.tone ?? ""}`}>{DOCUMENT_STATUS[row.status]?.label ?? humanize(row.status)}</span> },
            { key: "version_no", label: "Ver." },
            { key: "created_at", label: "Creato", render: (row) => formatDateTime(row.created_at) },
          ]}
          rows={documents.items}
          loading={documents.loading}
          error={documents.error}
          onRowClick={(row) => setOpenId(row.id)}
          emptyTitle="Nessun documento"
        />
      </Card>

      <ActionDialog
        open={createOpen}
        title="Emetti documento"
        description="Il documento viene generato dal modello selezionato con i dati indicati."
        onValuesChange={setCreateValues}
        fields={[
          {
            name: "template_id",
            label: "Modello",
            type: "select",
            options: templates.items.map((template) => ({
              value: template.id,
              label: `${template.code} · ${humanize(template.name_key)}`,
            })),
          },
          {
            name: "kind",
            label: "Tipo",
            type: "select",
            defaultValue: "OTHER",
            options: DOCUMENT_KINDS.map(([value, label]) => ({ value, label })),
          },
          ...templateVars.map((variable) => ({
            name: `var_${variable.key}`,
            label: variable.label_key ? humanize(variable.label_key) : variable.key,
            type: variable.type === "date" ? "date" : variable.type === "number" ? "number" : "text",
            required: Boolean(variable.required),
          })),
          { name: "encounter_id", label: "Ricovero / accesso (ID)" },
        ]}
        submitLabel="Emetti documento"
        size="lg"
        onClose={() => {
          setCreateOpen(false);
          setPatient(null);
        }}
        onSubmit={async (payload) => {
          if (!patient) throw new Error("Selezionare il paziente.");
          const data = {};
          for (const variable of templateVars) {
            const value = payload[`var_${variable.key}`];
            if (value !== undefined && String(value).trim() !== "") {
              data[variable.key] = value;
            }
          }
          const rest = { ...payload };
          for (const variable of templateVars) delete rest[`var_${variable.key}`];
          const created = await api.post("/documents", {
            ...rest,
            data,
            patient_id: patient.id,
          });
          documents.reload();
          setCreateOpen(false);
          setPatient(null);
          setOpenId(created.id);
        }}
      >
        <PatientSearchInput selected={patient} onSelect={setPatient} />
      </ActionDialog>

      <ActionDialog
        open={templateOpen}
        title="Nuovo modello di documento"
        fields={[
          { name: "code", label: "Codice", required: true },
          { name: "name_key", label: "Nome" },
          { name: "category", label: "Categoria", type: "select", options: ["CLINICAL", "ADMINISTRATIVE", "CONSENT"] },
          { name: "language", label: "Lingua", defaultValue: "it" },
        ]}
        submitLabel="Crea modello"
        onClose={() => setTemplateOpen(false)}
        onSubmit={async (payload) => {
          await api.post("/document-templates", payload);
          templates.reload();
        }}
      />

      {openId ? (
        <DocumentDetail
          documentId={openId}
          onClose={closeDetail}
          onChanged={documents.reload}
        />
      ) : null}
    </div>
  );
}
