// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import DataTable from "../components/DataTable.jsx";
import Modal from "../components/Modal.jsx";
import PageHeader, { StatCard } from "../components/PageHeader.jsx";
import RadiologyRequestDialog, {
  MODALITY_LABELS,
  PRIORITY_LABELS,
} from "../components/RadiologyRequestDialog.jsx";
import {
  RadiologyPriorityBadge,
  RadiologyStatusBadge,
} from "../components/RadiologyRequestsPanel.jsx";
import OrthancPanel from "../components/OrthancPanel.jsx";
import ReportExtras from "../components/ReportExtras.jsx";
import StudyPreview from "../components/StudyPreview.jsx";
import Tabs from "../components/Tabs.jsx";
import {
  Alert,
  Badge,
  Button,
  Card,
  ErrorAlert,
  LoadingBlock,
} from "../components/ui.jsx";
import { api, describeError, request } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { formatDateTime, formatMinutes, humanize } from "../lib/format.js";
import { useAsync } from "../lib/useList.js";

const TAB_LIST = [
  { id: "agenda", label: "Agenda" },
  { id: "richieste", label: "Richieste" },
  { id: "refertazione", label: "Refertazione" },
  { id: "orthanc", label: "Orthanc" },
  { id: "catalogo", label: "Catalogo" },
  { id: "statistiche", label: "Statistiche" },
];

const MODALITIES = ["RX", "CT", "MR", "US", "MAMMO", "OTHER"];

function localNow() {
  const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000);
  return now.toISOString().slice(0, 16);
}

function rowsOf(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items ?? [];
}

function Field({ label, children, hint }) {
  return (
    <label className="block">
      <span className="field-label">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-xs text-slate-500">{hint}</span> : null}
    </label>
  );
}

/* ---------------------------------------------------------------- dialogs */

function ScheduleDialog({ row, rooms, onClose, onSaved }) {
  const [scheduledAt, setScheduledAt] = useState(localNow());
  const [roomId, setRoomId] = useState(row?.room_id ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/radiology/requests/${row.id}/schedule`, {
        scheduled_at: `${scheduledAt}:00`,
        ...(roomId ? { room_id: roomId } : {}),
      });
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(row)}
      title="Pianifica l'esame"
      description={row ? `${row.exam_name} · ${row.patient_name}` : ""}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="radiology-schedule" disabled={busy}>
            {busy ? "Salvataggio…" : "Pianifica"}
          </Button>
        </>
      }
    >
      <form id="radiology-schedule" onSubmit={submit} className="space-y-3">
        <Field label="Data e ora">
          <input
            type="datetime-local"
            className="field-input"
            value={scheduledAt}
            onChange={(event) => setScheduledAt(event.target.value)}
            required
          />
        </Field>
        <Field label="Sala / apparecchiatura">
          <select
            className="field-input"
            value={roomId}
            onChange={(event) => setRoomId(event.target.value)}
          >
            <option value="">— Da assegnare —</option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.name}
              </option>
            ))}
          </select>
        </Field>
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

function CompleteDialog({ row, onClose, onSaved }) {
  const [images, setImages] = useState("");
  const [dose, setDose] = useState("");
  const [contrast, setContrast] = useState(false);
  const [agent, setAgent] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/radiology/requests/${row.id}/complete`, {
        ...(images ? { images_count: Number(images) } : {}),
        ...(dose ? { dose_dlp: Number(dose) } : {}),
        contrast_used: contrast,
        ...(agent ? { contrast_agent: agent } : {}),
        ...(notes ? { notes } : {}),
      });
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(row)}
      title="Completa l'esame"
      description={row ? `${row.exam_name} · ${row.patient_name}` : ""}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="radiology-complete" disabled={busy}>
            {busy ? "Salvataggio…" : "Registra esecuzione"}
          </Button>
        </>
      }
    >
      <form id="radiology-complete" onSubmit={submit} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Numero di immagini">
            <input
              type="number"
              min="1"
              className="field-input"
              value={images}
              onChange={(event) => setImages(event.target.value)}
            />
          </Field>
          <Field label="Dose (DLP, mGy·cm)">
            <input
              type="number"
              min="0"
              step="0.1"
              className="field-input"
              value={dose}
              onChange={(event) => setDose(event.target.value)}
            />
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={contrast}
            onChange={(event) => setContrast(event.target.checked)}
          />
          Mezzo di contrasto somministrato
        </label>
        {contrast ? (
          <Field label="Mezzo di contrasto">
            <input
              className="field-input"
              value={agent}
              onChange={(event) => setAgent(event.target.value)}
              placeholder="Es. Iodio 350 mg/mL, 100 mL"
            />
          </Field>
        ) : null}
        <Field label="Note tecniche">
          <textarea
            className="field-input min-h-16"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Incidenti, artefatti, collaborazione del paziente…"
          />
        </Field>
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

function CancelDialog({ row, onClose, onSaved }) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/radiology/requests/${row.id}/cancel`, { reason });
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(row)}
      title="Annulla la richiesta"
      description={row ? `${row.exam_name} · ${row.patient_name}` : ""}
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Indietro
          </Button>
          <Button type="submit" form="radiology-cancel" disabled={busy}>
            {busy ? "Annullamento…" : "Annulla richiesta"}
          </Button>
        </>
      }
    >
      <form id="radiology-cancel" onSubmit={submit} className="space-y-3">
        <Field label="Motivo" hint="Almeno 5 caratteri; resta nel registro di audit.">
          <textarea
            className="field-input min-h-20"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required
            minLength={5}
          />
        </Field>
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

function ReportDialog({ row, onClose, onSaved }) {
  const [form, setForm] = useState({
    technique: "",
    findings: "",
    impression: "",
    recommendation: "",
    comparison: "",
    critical_finding: false,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [extras, setExtras] = useState({ appointments: [], drugs: [] });
  const detail = useAsync(
    () => (row ? request(`/radiology/requests/${row.id}`) : Promise.resolve(null)),
    [row?.id],
  );
  const templates = useAsync(() => request("/radiology/report-templates"), []);
  const previous = useAsync(
    () =>
      row
        ? request(`/radiology/requests/${row.id}/previous-reports`)
        : Promise.resolve([]),
    [row?.id],
  );
  const [templateId, setTemplateId] = useState("");
  const [previousId, setPreviousId] = useState("");
  const [saveTemplateOpen, setSaveTemplateOpen] = useState(false);
  const [templateName, setTemplateName] = useState("");
  const [templateBusy, setTemplateBusy] = useState(false);
  const [templateError, setTemplateError] = useState(null);
  const [templateSaved, setTemplateSaved] = useState(false);

  const existing = detail.data?.report;
  useEffect(() => {
    if (!existing) return;
    setForm({
      technique: existing.technique ?? "",
      findings: existing.findings ?? "",
      impression: existing.impression ?? "",
      recommendation: existing.recommendation ?? "",
      comparison: existing.comparison ?? "",
      critical_finding: Boolean(existing.critical_finding),
    });
    setExtras({
      appointments: Array.isArray(existing.appointments) ? existing.appointments : [],
      drugs: Array.isArray(existing.drugs) ? existing.drugs : [],
    });
  }, [existing?.id]);

  function change(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }));
  }

  const templateRows = (Array.isArray(templates.data) ? templates.data : []).filter(
    (item) =>
      item.active &&
      (!item.exam_id || item.exam_id === row?.exam_id) &&
      (!item.modality || item.modality === row?.modality),
  );
  const previousRows = Array.isArray(previous.data) ? previous.data : [];

  function applyTemplate(value) {
    setTemplateId(value);
    const template = templateRows.find((item) => item.id === value);
    if (!template) return;
    setForm((current) => ({
      ...current,
      ...(template.technique ? { technique: template.technique } : {}),
      ...(template.findings ? { findings: template.findings } : {}),
      ...(template.impression ? { impression: template.impression } : {}),
      ...(template.recommendation ? { recommendation: template.recommendation } : {}),
    }));
  }

  function applyPrevious(value) {
    setPreviousId(value);
    const item = previousRows.find((entry) => entry.report_id === value);
    if (!item) return;
    const label = `${item.exam_name} del ${formatDateTime(item.performed_at)}`;
    setForm((current) => ({
      ...current,
      ...(item.technique ? { technique: item.technique } : {}),
      ...(item.findings ? { findings: item.findings } : {}),
      ...(item.impression ? { impression: item.impression } : {}),
      ...(item.recommendation ? { recommendation: item.recommendation } : {}),
      comparison: `Confronto con ${label}.`,
    }));
  }

  async function saveAsTemplate() {
    if (templateName.trim().length < 3) {
      setTemplateError(new Error("Indicare un nome di almeno 3 caratteri."));
      return;
    }
    setTemplateBusy(true);
    setTemplateError(null);
    try {
      await api.post("/radiology/report-templates", {
        name: templateName.trim(),
        modality: row?.modality,
        ...(row?.exam_id ? { exam_id: row.exam_id } : {}),
        technique: form.technique || undefined,
        findings: form.findings || undefined,
        impression: form.impression || undefined,
        recommendation: form.recommendation || undefined,
      });
      templates.reload();
      setTemplateName("");
      setSaveTemplateOpen(false);
      setTemplateSaved(true);
    } catch (caught) {
      setTemplateError(caught);
    } finally {
      setTemplateBusy(false);
    }
  }

  async function save(sign) {
    setBusy(true);
    setError(null);
    try {
      const studyId = row?.study_id ?? detail.data?.study?.id;
      if (!studyId) throw new Error("Studio non disponibile.");
      await api.post(`/radiology/studies/${studyId}/report`, {
        technique: form.technique || undefined,
        findings: form.findings,
        impression: form.impression,
        recommendation: form.recommendation || undefined,
        comparison: form.comparison || undefined,
        critical_finding: form.critical_finding,
        appointments: (extras.appointments ?? []).filter((item) =>
          String(item.description ?? "").trim(),
        ),
        drugs: extras.drugs ?? [],
      });
      if (sign) await api.post(`/radiology/studies/${studyId}/sign`);
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(row)}
      title="Refertazione"
      description={
        row
          ? `${row.exam_name} · ${row.patient_name} · ${
              row.accession_number ?? "senza accession"
            }`
          : ""
      }
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Chiudi
          </Button>
          <Button variant="secondary" onClick={() => save(false)} disabled={busy}>
            {busy ? "Salvataggio…" : "Salva bozza"}
          </Button>
          <Button onClick={() => save(true)} disabled={busy}>
            Firma referto
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {detail.loading ? <LoadingBlock label="Caricamento studio…" /> : null}
        {detail.error ? <ErrorAlert error={detail.error} /> : null}
        {detail.data?.study ? (
          <div className="grid gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600 sm:grid-cols-3">
            <span>Accession: {detail.data.study.accession_number}</span>
            <span>Eseguito: {formatDateTime(detail.data.study.performed_at)}</span>
            <span>Immagini: {detail.data.study.images_count ?? "—"}</span>
            <span>Sala: {detail.data.study.room_name ?? "—"}</span>
            <span>Tecnico: {detail.data.study.technologist_name ?? "—"}</span>
            <span>
              Contrasto:{" "}
              {detail.data.study.contrast_used
                ? detail.data.study.contrast_agent ?? "sì"
                : "no"}
            </span>
          </div>
        ) : null}
        {detail.data?.study?.orthanc_study_id ? (
          <StudyPreview orthancId={detail.data.study.orthanc_study_id} />
        ) : null}
        <div className="grid gap-3 rounded-lg border border-teal-100 bg-teal-50/40 p-3 sm:grid-cols-2">
          <Field label="Modello di referto" hint="Compila i campi con il testo pronto.">
            <select
              className="field-input"
              value={templateId}
              onChange={(event) => applyTemplate(event.target.value)}
            >
              <option value="">— Nessun modello —</option>
              {templateRows.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                  {item.exam_name ? ` · ${item.exam_name}` : ""}
                </option>
              ))}
            </select>
          </Field>
          <Field
            label="Copia da referto precedente"
            hint={
              previousRows.length
                ? "Riempie i campi con il referto scelto."
                : "Nessun referto firmato precedente per questo paziente."
            }
          >
            <select
              className="field-input"
              value={previousId}
              onChange={(event) => applyPrevious(event.target.value)}
              disabled={!previousRows.length}
            >
              <option value="">— Nessun referto —</option>
              {previousRows.map((item) => (
                <option key={item.report_id} value={item.report_id}>
                  {item.exam_name} · {formatDateTime(item.performed_at)}
                  {item.radiologist_name ? ` · ${item.radiologist_name}` : ""}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Tecnica">
          <textarea
            className="field-input min-h-14"
            value={form.technique}
            onChange={(event) => change("technique", event.target.value)}
            placeholder="Es. TC senza contrasto, strato da 1 mm, ricostruzioni MPR…"
          />
        </Field>
        <Field label="Reperti" hint="Descrizione obiettiva delle immagini.">
          <textarea
            className="field-input min-h-24"
            value={form.findings}
            onChange={(event) => change("findings", event.target.value)}
            required
          />
        </Field>
        <Field label="Conclusione">
          <textarea
            className="field-input min-h-20"
            value={form.impression}
            onChange={(event) => change("impression", event.target.value)}
            required
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Consigli / follow-up">
            <textarea
              className="field-input min-h-14"
              value={form.recommendation}
              onChange={(event) => change("recommendation", event.target.value)}
            />
          </Field>
          <Field label="Confronto con esami precedenti">
            <textarea
              className="field-input min-h-14"
              value={form.comparison}
              onChange={(event) => change("comparison", event.target.value)}
            />
          </Field>
        </div>
        <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <input
            type="checkbox"
            className="mt-0.5"
            checked={form.critical_finding}
            onChange={(event) => change("critical_finding", event.target.checked)}
          />
          <span>
            Repere critico: richiede comunicazione tracciata al clinico richiedente.
          </span>
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            onClick={() => setSaveTemplateOpen((value) => !value)}
            disabled={!form.findings && !form.impression}
          >
            Salva come modello
          </Button>
          {templateSaved ? (
            <span className="text-xs text-emerald-700">Modello salvato.</span>
          ) : null}
        </div>
        {saveTemplateOpen ? (
          <div className="flex flex-wrap items-end gap-2 rounded-lg border border-slate-200 p-3">
            <label className="min-w-56 flex-1">
              <span className="field-label">Nome del modello</span>
              <input
                className="field-input"
                value={templateName}
                onChange={(event) => setTemplateName(event.target.value)}
                placeholder="Es. TC torace HRCT normale"
              />
            </label>
            <Button onClick={saveAsTemplate} disabled={templateBusy}>
              {templateBusy ? "Salvataggio…" : "Salva modello"}
            </Button>
          </div>
        ) : null}
        {templateError ? (
          <Alert tone="error">{describeError(templateError)}</Alert>
        ) : null}
        <p className="text-xs text-slate-500">
          La bozza è modificabile. Dopo la firma il referto è definitivo: si integra solo
          con un addendum.
        </p>
        <ReportExtras value={extras} onChange={setExtras} />
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </div>
    </Modal>
  );
}

function DetailDialog({ requestId, onClose, onSaved }) {
  const [addendum, setAddendum] = useState("");
  const [notifiedTo, setNotifiedTo] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const detail = useAsync(
    () => (requestId ? request(`/radiology/requests/${requestId}`) : Promise.resolve(null)),
    [requestId],
  );

  const data = detail.data;
  const report = data?.report;
  const study = data?.study;

  async function act(path, payload) {
    setBusy(true);
    setError(null);
    try {
      await api.post(path, payload ?? {});
      detail.reload();
      onSaved?.();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(requestId)}
      title={data?.request?.exam_name ?? "Richiesta radiologica"}
      description={
        data?.request
          ? `${data.request.patient_name} · cartella ${data.request.chart_number ?? "—"} · ${
              data.request.origin_label
            }`
          : ""
      }
      onClose={onClose}
      size="xl"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Chiudi
          </Button>
          {report?.status === "DRAFT" ? (
            <Button onClick={() => act(`/radiology/studies/${study.id}/sign`)} disabled={busy}>
              Firma referto
            </Button>
          ) : null}
        </>
      }
    >
      {detail.loading ? <LoadingBlock label="Apertura della richiesta…" /> : null}
      {detail.error ? <ErrorAlert error={detail.error} /> : null}
      {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      {data ? (
        <div className="space-y-4 text-sm">
          <div className="flex flex-wrap gap-2">
            <RadiologyStatusBadge status={data.request.status} />
            <RadiologyPriorityBadge priority={data.request.priority} />
            <Badge tone="teal">{data.request.modality}</Badge>
            {report?.critical_finding ? <Badge tone="danger">Repere critico</Badge> : null}
            {report?.critical_finding && !report.critical_notified_at ? (
              <Badge tone="warning">Comunicazione da registrare</Badge>
            ) : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">Richiesta</p>
              <p className="mt-1 text-slate-700">
                <span className="font-medium">Quesito:</span>{" "}
                {data.request.clinical_question ?? "—"}
              </p>
              <p className="mt-1 text-slate-700">
                <span className="font-medium">Richiesta da:</span>{" "}
                {data.request.requested_by_name ?? "—"}
              </p>
              <p className="text-slate-700">
                <span className="font-medium">Quando:</span>{" "}
                {formatDateTime(data.request.requested_at)}
              </p>
              {data.request.scheduled_at ? (
                <p className="text-slate-700">
                  <span className="font-medium">Pianificata:</span>{" "}
                  {formatDateTime(data.request.scheduled_at)}
                </p>
              ) : null}
              {data.request.cancelled_reason ? (
                <p className="mt-1 text-rose-700">
                  Annullata: {data.request.cancelled_reason}
                </p>
              ) : null}
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">Esecuzione</p>
              {study ? (
                <>
                  <p className="mt-1 text-slate-700">
                    <span className="font-medium">Accession:</span> {study.accession_number}
                  </p>
                  <p className="text-slate-700">
                    <span className="font-medium">Eseguito:</span>{" "}
                    {formatDateTime(study.performed_at)}
                  </p>
                  <p className="text-slate-700">
                    <span className="font-medium">Sala:</span> {study.room_name ?? "—"} ·
                    tecnico {study.technologist_name ?? "—"}
                  </p>
                  <p className="text-slate-700">
                    <span className="font-medium">Immagini:</span>{" "}
                    {study.images_count ?? "—"} · dose {study.dose_dlp ?? "—"} mGy·cm
                  </p>
                  <p className="text-slate-700">
                    <span className="font-medium">Contrasto:</span>{" "}
                    {study.contrast_used ? study.contrast_agent ?? "sì" : "no"}
                  </p>
                  {study.notes ? (
                    <p className="mt-1 text-xs text-slate-600">{study.notes}</p>
                  ) : null}
                </>
              ) : (
                <p className="mt-2 text-slate-500">Esame non ancora eseguito.</p>
              )}
            </div>
          </div>

          {study?.orthanc_study_id ? (
            <StudyPreview orthancId={study.orthanc_study_id} />
          ) : null}

          {report ? (
            <div className="rounded-lg border border-slate-200 p-3">
              <div className="flex items-center justify-between">
                <p className="text-[11px] uppercase tracking-wide text-slate-500">
                  Referto {report.status === "FINAL" ? "firmato" : "in bozza"}
                </p>
                <span className="text-xs text-slate-500">
                  {report.radiologist_name ?? "—"}
                  {report.signed_at ? ` · ${formatDateTime(report.signed_at)}` : ""}
                </span>
              </div>
              {report.technique ? (
                <p className="mt-2 text-slate-700">
                  <span className="font-medium">Tecnica:</span> {report.technique}
                </p>
              ) : null}
              <p className="mt-2 whitespace-pre-wrap text-slate-800">
                <span className="font-medium">Reperti:</span> {report.findings}
              </p>
              <p className="mt-2 whitespace-pre-wrap text-slate-900">
                <span className="font-medium">Conclusione:</span> {report.impression}
              </p>
              {report.recommendation ? (
                <p className="mt-1 text-slate-700">
                  <span className="font-medium">Consigli:</span> {report.recommendation}
                </p>
              ) : null}
              {report.comparison ? (
                <p className="mt-1 text-slate-700">
                  <span className="font-medium">Confronto:</span> {report.comparison}
                </p>
              ) : null}
              {report.addendum ? (
                <p className="mt-2 whitespace-pre-wrap rounded-md bg-slate-50 p-2 text-xs text-slate-700">
                  {report.addendum}
                </p>
              ) : null}

              {report.critical_finding ? (
                <div className="mt-3 rounded-md border border-rose-200 bg-rose-50 p-3">
                  <p className="text-xs font-semibold text-rose-800">
                    Repere critico
                    {report.critical_notified_at
                      ? ` · comunicato a ${report.critical_notified_to ?? "—"} il ${formatDateTime(
                          report.critical_notified_at,
                        )}`
                      : " · comunicazione non ancora registrata"}
                  </p>
                  {!report.critical_notified_at ? (
                    <div className="mt-2 flex flex-wrap items-end gap-2">
                      <input
                        className="field-input flex-1"
                        placeholder="A chi è stato comunicato (nome e ruolo)"
                        value={notifiedTo}
                        onChange={(event) => setNotifiedTo(event.target.value)}
                      />
                      <Button
                        onClick={() =>
                          act(`/radiology/studies/${study.id}/critical-notify`, {
                            notified_to: notifiedTo,
                          })
                        }
                        disabled={busy || notifiedTo.trim().length < 2}
                      >
                        Registra comunicazione
                      </Button>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {report.status === "FINAL" ? (
                <div className="mt-3">
                  <textarea
                    className="field-input min-h-14"
                    placeholder="Addendum al referto firmato (integrazione datata)…"
                    value={addendum}
                    onChange={(event) => setAddendum(event.target.value)}
                  />
                  <Button
                    variant="secondary"
                    className="mt-2"
                    onClick={() => act(`/radiology/studies/${study.id}/addendum`, { addendum })}
                    disabled={busy || addendum.trim().length < 3}
                  >
                    Aggiungi addendum
                  </Button>
                </div>
              ) : null}
            </div>
          ) : null}

          {data.history?.length ? (
            <div>
              <p className="text-[11px] uppercase tracking-wide text-slate-500">
                Esami precedenti del paziente
              </p>
              <ul className="mt-1 space-y-1 text-xs text-slate-600">
                {data.history.map((item) => (
                  <li key={item.id}>
                    {formatDateTime(item.requested_at)} · {item.exam_name} ·{" "}
                    {humanize(item.status)}
                    {item.accession_number ? ` · ${item.accession_number}` : ""}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </Modal>
  );
}

function ExamDialog({ open, onClose, onSaved, exam }) {
  const [form, setForm] = useState({
    code: exam?.code ?? "",
    name: exam?.name ?? "",
    modality: exam?.modality ?? "RX",
    body_part: exam?.body_part ?? "",
    duration_minutes: exam?.duration_minutes ?? 15,
    contrast_required: exam?.contrast_required ?? false,
    preparation: exam?.preparation ?? "",
    active: exam?.active ?? true,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = {
        name: form.name,
        modality: form.modality,
        body_part: form.body_part,
        duration_minutes: Number(form.duration_minutes),
        contrast_required: form.contrast_required,
        preparation: form.preparation || undefined,
        active: form.active,
      };
      if (exam) {
        await api.patch(`/radiology/exams/${exam.id}`, payload);
      } else {
        await api.post("/radiology/exams", { ...payload, code: form.code });
      }
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  function change(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }));
  }

  return (
    <Modal
      open={open}
      title={exam ? `Modifica ${exam.name}` : "Nuovo esame a catalogo"}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="radiology-exam" disabled={busy}>
            {busy ? "Salvataggio…" : "Salva"}
          </Button>
        </>
      }
    >
      <form id="radiology-exam" onSubmit={submit} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Codice">
            <input
              className="field-input"
              value={form.code}
              onChange={(event) => change("code", event.target.value.toUpperCase())}
              disabled={Boolean(exam)}
              required
            />
          </Field>
          <Field label="Modalità">
            <select
              className="field-input"
              value={form.modality}
              onChange={(event) => change("modality", event.target.value)}
            >
              {MODALITIES.map((value) => (
                <option key={value} value={value}>
                  {MODALITY_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Denominazione">
          <input
            className="field-input"
            value={form.name}
            onChange={(event) => change("name", event.target.value)}
            required
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Distretto anatomico">
            <input
              className="field-input"
              value={form.body_part}
              onChange={(event) => change("body_part", event.target.value)}
              required
            />
          </Field>
          <Field label="Durata (minuti)">
            <input
              type="number"
              min="5"
              max="240"
              className="field-input"
              value={form.duration_minutes}
              onChange={(event) => change("duration_minutes", event.target.value)}
            />
          </Field>
        </div>
        <Field label="Preparazione">
          <textarea
            className="field-input min-h-16"
            value={form.preparation}
            onChange={(event) => change("preparation", event.target.value)}
            placeholder="Digiuno, allergie, rimozione oggetti metallici…"
          />
        </Field>
        <div className="flex gap-4 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.contrast_required}
              onChange={(event) => change("contrast_required", event.target.checked)}
            />
            Richiede contrasto
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.active}
              onChange={(event) => change("active", event.target.checked)}
            />
            Attivo
          </label>
        </div>
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

function TemplateDialog({ open, onClose, onSaved, template, exams }) {
  const [form, setForm] = useState({
    name: template?.name ?? "",
    modality: template?.modality ?? "",
    exam_id: template?.exam_id ?? "",
    technique: template?.technique ?? "",
    findings: template?.findings ?? "",
    impression: template?.impression ?? "",
    recommendation: template?.recommendation ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  function change(name, value) {
    setForm((previous) => ({ ...previous, [name]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = {
        name: form.name,
        modality: form.modality || null,
        exam_id: form.exam_id || null,
        technique: form.technique || null,
        findings: form.findings || null,
        impression: form.impression || null,
        recommendation: form.recommendation || null,
      };
      if (template) {
        await api.patch(`/radiology/report-templates/${template.id}`, payload);
      } else {
        await api.post("/radiology/report-templates", payload);
      }
      onSaved();
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  const examChoices = form.modality
    ? exams.filter((item) => item.modality === form.modality)
    : exams;

  return (
    <Modal
      open={open}
      title={template ? `Modifica ${template.name}` : "Nuovo modello di referto"}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="radiology-template" disabled={busy}>
            {busy ? "Salvataggio…" : "Salva"}
          </Button>
        </>
      }
    >
      <form id="radiology-template" onSubmit={submit} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Nome">
            <input
              className="field-input"
              value={form.name}
              onChange={(event) => change("name", event.target.value)}
              required
              minLength={3}
            />
          </Field>
          <Field label="Modalità" hint="Vuoto: valido per tutte.">
            <select
              className="field-input"
              value={form.modality}
              onChange={(event) => change("modality", event.target.value)}
            >
              <option value="">Tutte</option>
              {MODALITIES.map((value) => (
                <option key={value} value={value}>
                  {MODALITY_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Esame" hint="Vuoto: valido per la modalità.">
            <select
              className="field-input"
              value={form.exam_id}
              onChange={(event) => change("exam_id", event.target.value)}
            >
              <option value="">Qualsiasi esame</option>
              {examChoices.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Tecnica">
          <textarea
            className="field-input min-h-14"
            value={form.technique}
            onChange={(event) => change("technique", event.target.value)}
          />
        </Field>
        <Field label="Reperti">
          <textarea
            className="field-input min-h-24"
            value={form.findings}
            onChange={(event) => change("findings", event.target.value)}
          />
        </Field>
        <Field label="Conclusione">
          <textarea
            className="field-input min-h-20"
            value={form.impression}
            onChange={(event) => change("impression", event.target.value)}
          />
        </Field>
        <Field label="Consigli / follow-up">
          <textarea
            className="field-input min-h-14"
            value={form.recommendation}
            onChange={(event) => change("recommendation", event.target.value)}
          />
        </Field>
        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}

/* ------------------------------------------------------------------- page */

export default function RadiologyPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tab, setTab] = useState("agenda");
  const [modality, setModality] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [originFilter, setOriginFilter] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [createOpen, setCreateOpen] = useState(false);
  const [scheduleFor, setScheduleFor] = useState(null);
  const [completeFor, setCompleteFor] = useState(null);
  const [cancelFor, setCancelFor] = useState(null);
  const [reportFor, setReportFor] = useState(null);
  const [examDialog, setExamDialog] = useState(null);
  const [templateDialog, setTemplateDialog] = useState(null);
  const focusId = searchParams.get("request");

  const refresh = () => setRefreshKey((value) => value + 1);

  const worklist = useAsync(
    () => request(`/radiology/worklist${modality ? `?modality=${modality}` : ""}`),
    [modality, refreshKey],
  );

  const requestsQuery = useMemo(() => {
    const params = new URLSearchParams({ limit: "200" });
    if (statusFilter) params.set("status", statusFilter);
    if (priorityFilter) params.set("priority", priorityFilter);
    if (modality) params.set("modality", modality);
    if (originFilter) params.set("origin", originFilter);
    return params.toString();
  }, [statusFilter, priorityFilter, modality, originFilter]);

  const requestsList = useAsync(
    () => request(`/radiology/requests?${requestsQuery}`),
    [requestsQuery, refreshKey],
  );
  const awaiting = useAsync(() => request("/radiology/awaiting-report"), [refreshKey]);
  const exams = useAsync(() => request("/radiology/exams"), [refreshKey]);
  const templatesState = useAsync(() => request("/radiology/report-templates"), [refreshKey]);
  const stats = useAsync(() => request("/radiology/stats"), [refreshKey]);
  const roomsState = useAsync(() => request("/reference/rooms"), []);
  const departments = useAsync(() => request("/reference/departments"), []);

  const radiologyId = rowsOf(departments.data).find((d) => d.code === "RAD")?.id;
  const roomRows = rowsOf(roomsState.data);
  const rooms = useMemo(() => {
    const filtered = roomRows.filter(
      (room) =>
        (radiologyId && room.department_id === radiologyId) ||
        room.department_code === "RAD" ||
        room.kind === "IMAGING",
    );
    return filtered.length ? filtered : roomRows;
  }, [roomRows, radiologyId]);

  const worklistRows = worklist.data?.rows ?? [];
  const awaitingRows = rowsOf(awaiting.data);
  const statsData = stats.data;
  const examRows = rowsOf(exams.data);
  const templateRows = rowsOf(templatesState.data);

  async function claimStudy(row, action) {
    await api.post(`/radiology/studies/${row.study_id}/${action}`, {});
    refresh();
  }

  function closeFocus() {
    const next = new URLSearchParams(searchParams);
    next.delete("request");
    setSearchParams(next, { replace: true });
  }

  const columns = [
    {
      key: "patient_name",
      label: "Paziente",
      render: (row) => (
        <span>
          <span className="font-medium text-slate-900">{row.patient_name}</span>
          <span className="block text-[11px] text-slate-500">
            {row.chart_number ?? "—"} · {row.origin_label}
          </span>
        </span>
      ),
    },
    {
      key: "exam_name",
      label: "Esame",
      render: (row) => (
        <span>
          <span className="text-slate-800">{row.exam_name}</span>
          <span className="block text-[11px] text-slate-500">
            {row.modality} · {row.body_part}
          </span>
        </span>
      ),
    },
    {
      key: "priority",
      label: "Priorità",
      render: (row) => <RadiologyPriorityBadge priority={row.priority} />,
    },
    {
      key: "status",
      label: "Stato",
      render: (row) => <RadiologyStatusBadge status={row.status} />,
    },
    {
      key: "scheduled_at",
      label: "Pianificata",
      render: (row) => (
        <span className="text-xs text-slate-600">
          {row.scheduled_at ? (
            formatDateTime(row.scheduled_at)
          ) : (
            <span>
              Da pianificare
              {row.waiting_minutes ? (
                <span className="block text-[11px] text-slate-400">
                  in coda da {formatMinutes(row.waiting_minutes)}
                </span>
              ) : null}
            </span>
          )}
        </span>
      ),
    },
    {
      key: "actions",
      label: "",
      align: "right",
      render: (row) => (
        <span className="flex flex-wrap justify-end gap-1">
          <button
            type="button"
            className="text-xs font-semibold text-teal-700 hover:underline"
            onClick={(event) => {
              event.stopPropagation();
              setSearchParams({ request: row.id });
            }}
          >
            Apri
          </button>
          {["REQUESTED", "SCHEDULED"].includes(row.status) ? (
            <button
              type="button"
              className="text-xs font-semibold text-slate-600 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                setScheduleFor(row);
              }}
            >
              Pianifica
            </button>
          ) : null}
          {["REQUESTED", "SCHEDULED"].includes(row.status) ? (
            <button
              type="button"
              className="text-xs font-semibold text-slate-600 hover:underline"
              onClick={async (event) => {
                event.stopPropagation();
                await api.post(`/radiology/requests/${row.id}/arrive`, {});
                refresh();
              }}
            >
              Arrivato
            </button>
          ) : null}
          {["SCHEDULED", "ARRIVED"].includes(row.status) ? (
            <button
              type="button"
              className="text-xs font-semibold text-teal-700 hover:underline"
              onClick={async (event) => {
                event.stopPropagation();
                await api.post(`/radiology/requests/${row.id}/start`, {});
                refresh();
              }}
            >
              Avvia
            </button>
          ) : null}
          {row.status === "IN_PROGRESS" ? (
            <button
              type="button"
              className="text-xs font-semibold text-teal-700 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                setCompleteFor(row);
              }}
            >
              Completa
            </button>
          ) : null}
          {row.status === "COMPLETED" ? (
            <button
              type="button"
              className="text-xs font-semibold text-teal-700 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                setReportFor(row);
              }}
            >
              Referta
            </button>
          ) : null}
          {["REQUESTED", "SCHEDULED", "ARRIVED"].includes(row.status) ? (
            <button
              type="button"
              className="text-xs font-semibold text-rose-600 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                setCancelFor(row);
              }}
            >
              Annulla
            </button>
          ) : null}
        </span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Diagnostica per immagini"
        title="Radiologia"
        description="Richieste da PS, reparti e ambulatori; agenda delle sale, esecuzione tecnica, refertazione e reperti critici."
        actions={
          <>
            <Button variant="secondary" onClick={refresh}>
              Aggiorna
            </Button>
            <Button onClick={() => setCreateOpen(true)}>Nuova richiesta</Button>
          </>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="In carico"
          value={statsData?.open_requests ?? "—"}
          hint="Richieste non ancora refertate"
          tone={statsData?.open_requests ? "warning" : "default"}
        />
        <StatCard
          label="Da refertare"
          value={statsData?.awaiting_report ?? "—"}
          hint="Esami eseguiti senza referto firmato"
          tone={statsData?.awaiting_report ? "alert" : "default"}
        />
        <StatCard
          label="Critici da comunicare"
          value={statsData?.critical_pending ?? "—"}
          hint="Reperti critici senza traccia di comunicazione"
          tone={statsData?.critical_pending ? "alert" : "success"}
        />
        <StatCard
          label="Tempo medio referto"
          value={
            statsData?.average_turnaround_minutes
              ? formatMinutes(statsData.average_turnaround_minutes)
              : "—"
          }
          hint="Dalla richiesta alla firma (30 giorni)"
        />
      </div>

      <div className="mt-5 flex flex-wrap items-end gap-3">
        <div>
          <span className="field-label">Modalità</span>
          <select
            className="field-input"
            value={modality}
            onChange={(event) => setModality(event.target.value)}
          >
            <option value="">Tutte</option>
            {MODALITIES.map((value) => (
              <option key={value} value={value}>
                {MODALITY_LABELS[value]}
              </option>
            ))}
          </select>
        </div>
        {tab === "richieste" ? (
          <>
            <div>
              <span className="field-label">Stato</span>
              <select
                className="field-input"
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
              >
                <option value="">Tutti gli stati</option>
                <option value="REQUESTED">Richiesta</option>
                <option value="SCHEDULED">Pianificata</option>
                <option value="ARRIVED">In attesa</option>
                <option value="IN_PROGRESS">In corso</option>
                <option value="COMPLETED">Eseguita</option>
                <option value="REPORTED">Refertata</option>
                <option value="CANCELLED">Annullata</option>
              </select>
            </div>
            <div>
              <span className="field-label">Priorità</span>
              <select
                className="field-input"
                value={priorityFilter}
                onChange={(event) => setPriorityFilter(event.target.value)}
              >
                <option value="">Tutte</option>
                {Object.entries(PRIORITY_LABELS).map(([value, text]) => (
                  <option key={value} value={value}>
                    {text}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <span className="field-label">Provenienza</span>
              <select
                className="field-input"
                value={originFilter}
                onChange={(event) => setOriginFilter(event.target.value)}
              >
                <option value="">Tutte</option>
                <option value="ER">Pronto soccorso</option>
                <option value="WARD">Ricovero</option>
                <option value="OUTPATIENT">Ambulatorio</option>
              </select>
            </div>
          </>
        ) : null}
      </div>

      <div className="mt-4">
        <Tabs
          tabs={TAB_LIST.map((item) =>
            item.id === "agenda"
              ? { ...item, count: worklistRows.length }
              : item.id === "refertazione"
                ? { ...item, count: awaitingRows.length }
                : item,
          )}
          value={tab}
          onChange={setTab}
        />
      </div>

      {tab === "agenda" ? (
        <Card>
          {worklist.error ? (
            <div className="p-4">
              <ErrorAlert error={worklist.error} />
            </div>
          ) : null}
          <DataTable
            columns={columns}
            rows={worklistRows}
            loading={worklist.loading}
            emptyTitle="Agenda vuota"
            emptyDescription="Nessuna richiesta in carico con i filtri attuali."
            onRowClick={(row) => setSearchParams({ request: row.id })}
          />
        </Card>
      ) : null}

      {tab === "richieste" ? (
        <Card>
          {requestsList.error ? (
            <div className="p-4">
              <ErrorAlert error={requestsList.error} />
            </div>
          ) : null}
          <DataTable
            columns={columns}
            rows={rowsOf(requestsList.data)}
            loading={requestsList.loading}
            emptyTitle="Nessuna richiesta"
            onRowClick={(row) => setSearchParams({ request: row.id })}
          />
        </Card>
      ) : null}

      {tab === "refertazione" ? (
        <Card>
          {awaiting.error ? (
            <div className="p-4">
              <ErrorAlert error={awaiting.error} />
            </div>
          ) : null}
          <DataTable
            columns={[
              {
                key: "patient_name",
                label: "Paziente",
                render: (row) => (
                  <span>
                    <span className="font-medium text-slate-900">{row.patient_name}</span>
                    <span className="block text-[11px] text-slate-500">
                      {row.chart_number ?? "—"} · {row.origin_label}
                    </span>
                  </span>
                ),
              },
              { key: "exam_name", label: "Esame" },
              {
                key: "priority",
                label: "Priorità",
                render: (row) => <RadiologyPriorityBadge priority={row.priority} />,
              },
              {
                key: "assigned_radiologist_name",
                label: "In carico",
                render: (row) =>
                  row.assigned_radiologist_name ? (
                    <Badge tone="teal">{row.assigned_radiologist_name}</Badge>
                  ) : (
                    <span className="text-xs text-slate-400">Libero</span>
                  ),
              },
              {
                key: "accession_number",
                label: "Accession",
                render: (row) => (
                  <span className="font-mono text-xs">{row.accession_number ?? "—"}</span>
                ),
              },
              {
                key: "performed_at",
                label: "Eseguito",
                render: (row) => (
                  <span className="text-xs text-slate-600">
                    {formatDateTime(row.performed_at)}
                  </span>
                ),
              },
              {
                key: "report_status",
                label: "Referto",
                render: (row) =>
                  row.report_status === "DRAFT" ? (
                    <Badge tone="warning">Bozza</Badge>
                  ) : (
                    <Badge tone="neutral">Da iniziare</Badge>
                  ),
              },
              {
                key: "actions",
                label: "",
                align: "right",
                render: (row) => {
                  const mine = row.assigned_radiologist_id === user?.id;
                  const claimedByOther =
                    Boolean(row.assigned_radiologist_id) && !mine;
                  return (
                    <span className="flex flex-wrap justify-end gap-2">
                      <button
                        type="button"
                        className="text-xs font-semibold text-slate-600 hover:underline"
                        onClick={(event) => {
                          event.stopPropagation();
                          setSearchParams({ request: row.id });
                        }}
                      >
                        Scheda
                      </button>
                      {!row.assigned_radiologist_id && row.study_id ? (
                        <button
                          type="button"
                          className="text-xs font-semibold text-teal-700 hover:underline"
                          onClick={(event) => {
                            event.stopPropagation();
                            claimStudy(row, "claim");
                          }}
                        >
                          Prendi in carico
                        </button>
                      ) : null}
                      {mine && row.study_id ? (
                        <button
                          type="button"
                          className="text-xs font-semibold text-slate-600 hover:underline"
                          onClick={(event) => {
                            event.stopPropagation();
                            claimStudy(row, "release");
                          }}
                        >
                          Rilascia
                        </button>
                      ) : null}
                      {!claimedByOther ? (
                        <button
                          type="button"
                          className="text-xs font-semibold text-teal-700 hover:underline"
                          onClick={(event) => {
                            event.stopPropagation();
                            setReportFor(row);
                          }}
                        >
                          Referta
                        </button>
                      ) : null}
                    </span>
                  );
                },
              },
            ]}
            rows={awaitingRows}
            loading={awaiting.loading}
            emptyTitle="Nessun esame da refertare"
            emptyDescription="Tutti gli esami eseguiti hanno un referto firmato."
          />
        </Card>
      ) : null}

      {tab === "orthanc" ? (
        <OrthancPanel
          refreshKey={refreshKey}
          onOpenRequest={(id) => setSearchParams({ request: id })}
          onChanged={refresh}
        />
      ) : null}

      {tab === "catalogo" ? (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Nomenclatore</h2>
              <p className="text-xs text-slate-500">
                {examRows.length} esami · durata e preparazione guidano l'agenda.
              </p>
            </div>
            <Button onClick={() => setExamDialog({ exam: null })}>Nuovo esame</Button>
          </div>
          {exams.error ? (
            <div className="p-4">
              <ErrorAlert error={exams.error} />
            </div>
          ) : null}
          <DataTable
            columns={[
              {
                key: "code",
                label: "Codice",
                render: (row) => <span className="font-mono text-xs">{row.code}</span>,
              },
              { key: "name", label: "Esame" },
              { key: "modality", label: "Modalità" },
              { key: "body_part", label: "Distretto" },
              {
                key: "duration_minutes",
                label: "Durata",
                render: (row) => `${row.duration_minutes} min`,
              },
              {
                key: "contrast_required",
                label: "Contrasto",
                render: (row) =>
                  row.contrast_required ? (
                    <Badge tone="warning">Sì</Badge>
                  ) : (
                    <span className="text-xs text-slate-400">No</span>
                  ),
              },
              {
                key: "active",
                label: "Stato",
                render: (row) =>
                  row.active ? (
                    <Badge tone="success">Attivo</Badge>
                  ) : (
                    <Badge tone="neutral">Disattivato</Badge>
                  ),
              },
              {
                key: "actions",
                label: "",
                align: "right",
                render: (row) => (
                  <button
                    type="button"
                    className="text-xs font-semibold text-teal-700 hover:underline"
                    onClick={(event) => {
                      event.stopPropagation();
                      setExamDialog({ exam: row });
                    }}
                  >
                    Modifica
                  </button>
                ),
              },
            ]}
            rows={examRows}
            loading={exams.loading}
            emptyTitle="Catalogo vuoto"
          />
        </Card>
      ) : null}

      {tab === "catalogo" ? (
        <Card className="mt-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Modelli di referto</h2>
              <p className="text-xs text-slate-500">
                Testi pronti per esame o modalità, richiamabili in refertazione.
              </p>
            </div>
            <Button onClick={() => setTemplateDialog({ template: null })}>
              Nuovo modello
            </Button>
          </div>
          {templatesState.error ? (
            <div className="p-4">
              <ErrorAlert error={templatesState.error} />
            </div>
          ) : null}
          <DataTable
            dense
            columns={[
              { key: "name", label: "Nome" },
              {
                key: "modality",
                label: "Modalità",
                render: (row) =>
                  row.modality ? (MODALITY_LABELS[row.modality] ?? row.modality) : "Tutte",
              },
              {
                key: "exam_name",
                label: "Esame",
                render: (row) => row.exam_name ?? "Qualsiasi",
              },
              {
                key: "impression",
                label: "Conclusione",
                render: (row) => (
                  <span className="line-clamp-2 block max-w-md text-xs text-slate-600">
                    {row.impression || "—"}
                  </span>
                ),
              },
              {
                key: "actions",
                label: "",
                align: "right",
                render: (row) => (
                  <span className="flex justify-end gap-2">
                    <button
                      type="button"
                      className="text-xs font-semibold text-teal-700 hover:underline"
                      onClick={() => setTemplateDialog({ template: row })}
                    >
                      Modifica
                    </button>
                    <button
                      type="button"
                      className="text-xs font-semibold text-rose-600 hover:underline"
                      onClick={async () => {
                        await api.del(`/radiology/report-templates/${row.id}`);
                        refresh();
                      }}
                    >
                      Elimina
                    </button>
                  </span>
                ),
              },
            ]}
            rows={templateRows}
            loading={templatesState.loading}
            emptyTitle="Nessun modello di referto"
            emptyDescription="Crea un modello dal Catalogo o salva un referto come modello in refertazione."
          />
        </Card>
      ) : null}

      {tab === "statistiche" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Attività per modalità</h2>
            <p className="text-xs text-slate-500">
              Richieste degli ultimi 30 giorni
              {statsData
                ? ` · ${formatDateTime(statsData.from)} – ${formatDateTime(statsData.to)}`
                : ""}
            </p>
            <div className="mt-3 space-y-2">
              {(statsData?.by_modality ?? []).map((item) => (
                <div key={item.modality} className="flex items-center gap-3">
                  <span className="w-24 text-sm text-slate-700">
                    {MODALITY_LABELS[item.modality] ?? item.modality}
                  </span>
                  <div className="h-2 flex-1 rounded-full bg-slate-100">
                    <div
                      className="h-2 rounded-full bg-teal-500"
                      style={{
                        width: `${
                          statsData?.requested
                            ? Math.round((item.count / statsData.requested) * 100)
                            : 0
                        }%`,
                      }}
                    />
                  </div>
                  <span className="w-8 text-right text-sm font-medium text-slate-700">
                    {item.count}
                  </span>
                </div>
              ))}
              {!statsData?.by_modality?.length ? (
                <p className="text-sm text-slate-500">Nessuna richiesta nel periodo.</p>
              ) : null}
            </div>
          </Card>
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-slate-900">Priorità e tempi</h2>
            <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
              {(statsData?.by_priority ?? []).map((item) => (
                <div key={item.priority} className="rounded-lg border border-slate-200 p-3">
                  <dt className="text-xs uppercase tracking-wide text-slate-500">
                    {item.label}
                  </dt>
                  <dd className="text-lg font-semibold text-slate-900">{item.count}</dd>
                </div>
              ))}
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs uppercase tracking-wide text-slate-500">Esaminati</dt>
                <dd className="text-lg font-semibold text-slate-900">
                  {statsData?.completed ?? "—"}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs uppercase tracking-wide text-slate-500">Refertati</dt>
                <dd className="text-lg font-semibold text-slate-900">
                  {statsData?.reported ?? "—"}
                </dd>
              </div>
            </dl>
            <p className="mt-3 text-xs text-slate-500">
              Annullamenti: {statsData?.cancelled ?? 0}. Il tempo medio si misura dalla
              richiesta alla firma del referto.
            </p>
          </Card>
        </div>
      ) : null}

      <RadiologyRequestDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={refresh}
      />
      {scheduleFor ? (
        <ScheduleDialog
          row={scheduleFor}
          rooms={rooms}
          onClose={() => setScheduleFor(null)}
          onSaved={refresh}
        />
      ) : null}
      {completeFor ? (
        <CompleteDialog
          row={completeFor}
          onClose={() => setCompleteFor(null)}
          onSaved={refresh}
        />
      ) : null}
      {cancelFor ? (
        <CancelDialog row={cancelFor} onClose={() => setCancelFor(null)} onSaved={refresh} />
      ) : null}
      {reportFor ? (
        <ReportDialog row={reportFor} onClose={() => setReportFor(null)} onSaved={refresh} />
      ) : null}
      {focusId ? (
        <DetailDialog requestId={focusId} onClose={closeFocus} onSaved={refresh} />
      ) : null}
      {examDialog ? (
        <ExamDialog
          open
          exam={examDialog.exam}
          onClose={() => setExamDialog(null)}
          onSaved={refresh}
        />
      ) : null}
      {templateDialog ? (
        <TemplateDialog
          open
          template={templateDialog.template}
          exams={examRows}
          onClose={() => setTemplateDialog(null)}
          onSaved={refresh}
        />
      ) : null}
    </div>
  );
}
