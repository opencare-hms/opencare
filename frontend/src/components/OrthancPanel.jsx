// SPDX-License-Identifier: AGPL-3.0-or-later
import { useState } from "react";

import DataTable from "./DataTable.jsx";
import Modal from "./Modal.jsx";
import PatientSearchInput from "./PatientSearchInput.jsx";
import { Alert, Badge, Button, Card, ErrorAlert } from "./ui.jsx";
import { api, describeError, executeOperation, request } from "../lib/api.js";
import { useAsync } from "../lib/useList.js";

function rowsOf(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items ?? [];
}

function studyWhen(row) {
  if (!row?.study_date) return "—";
  const [year, month, day] = row.study_date.split("-");
  const time = row.study_time ? ` ${row.study_time.slice(0, 5)}` : "";
  return `${day}/${month}/${year}${time}`;
}

function birthWhen(value) {
  if (!value) return null;
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}

export default function OrthancPanel({ refreshKey = 0, onOpenRequest, onChanged }) {
  const studies = useAsync(() => request("/radiology/orthanc/studies"), [refreshKey]);
  const exams = useAsync(() => request("/radiology/exams?active_only=true"), []);

  const [preview, setPreview] = useState(null);
  const [importRow, setImportRow] = useState(null);
  const [importPatient, setImportPatient] = useState(null);
  const [importExamId, setImportExamId] = useState("");
  const [importBusy, setImportBusy] = useState(false);
  const [importError, setImportError] = useState(null);
  const [imported, setImported] = useState(null);

  const rows = rowsOf(studies.data);
  const examList = rowsOf(exams.data).filter((exam) => exam.active);

  async function openPreview(row) {
    setPreview({ row, url: null, loading: true, error: null });
    try {
      const result = await executeOperation({
        method: "GET",
        path: `/radiology/orthanc/studies/${encodeURIComponent(row.orthanc_id)}/preview`,
      });
      if (!result.blob) throw new Error("Anteprima non disponibile per questo studio.");
      const url = URL.createObjectURL(result.blob);
      setPreview((current) =>
        current ? { ...current, url, loading: false, error: null } : current,
      );
    } catch (caught) {
      setPreview((current) =>
        current ? { ...current, loading: false, error: caught } : current,
      );
    }
  }

  function closePreview() {
    if (preview?.url) URL.revokeObjectURL(preview.url);
    setPreview(null);
  }

  function openImport(row) {
    setImported(null);
    setImportError(null);
    setImportPatient(null);
    setImportRow(row);
    const modality = row.modalities?.[0];
    const description = String(row.description ?? "").toLowerCase();
    const byModality = examList.filter((exam) => exam.modality === modality);
    const exact = byModality.find(
      (exam) =>
        description &&
        (exam.name.toLowerCase().includes(description.slice(0, 10)) ||
          description.includes(exam.name.toLowerCase().slice(0, 10))),
    );
    setImportExamId((exact ?? byModality[0] ?? examList[0])?.id ?? "");
  }

  async function submitImport() {
    if (!importRow || !importPatient || !importExamId) return;
    setImportBusy(true);
    setImportError(null);
    try {
      const created = await api.post("/radiology/orthanc/import", {
        orthanc_study_id: importRow.orthanc_id,
        patient_id: importPatient.id,
        exam_id: importExamId,
      });
      setImported({
        requestId: created.id,
        patient: importRow.patient_name || importRow.patient_id || "Paziente",
      });
      setImportRow(null);
      studies.reload();
      onChanged?.();
    } catch (caught) {
      setImportError(caught);
    } finally {
      setImportBusy(false);
    }
  }

  const columns = [
    {
      key: "patient_name",
      label: "Paziente",
      render: (row) => (
        <span>
          <span className="font-medium text-slate-900">
            {row.patient_name || "—"}
          </span>
          <span className="block text-[11px] text-slate-500">
            {[row.patient_id, birthWhen(row.birth_date) ? `n. ${birthWhen(row.birth_date)}` : null]
              .filter(Boolean)
              .join(" · ") || "—"}
          </span>
        </span>
      ),
    },
    {
      key: "study_date",
      label: "Data esame",
      render: (row) => <span className="text-xs text-slate-600">{studyWhen(row)}</span>,
    },
    {
      key: "modalities",
      label: "Modalità",
      render: (row) =>
        row.modalities?.length ? (
          <span className="font-mono text-xs">{row.modalities.join(", ")}</span>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
    {
      key: "description",
      label: "Esame",
      render: (row) => (
        <span>
          <span className="text-slate-800">{row.description || "Senza descrizione"}</span>
          <span className="block font-mono text-[11px] text-slate-500">
            {row.accession_number || "senza accession"}
          </span>
        </span>
      ),
    },
    {
      key: "instances_count",
      label: "Contenuto",
      render: (row) => (
        <span className="text-xs text-slate-600">
          {row.series_count} serie · {row.instances_count} immagini
        </span>
      ),
    },
    {
      key: "actions",
      label: "",
      align: "right",
      render: (row) => (
        <span className="flex flex-wrap items-center justify-end gap-2">
          {row.request_id ? <Badge tone="success">Importato</Badge> : null}
          {row.instances_count > 0 ? (
            <button
              type="button"
              className="text-xs font-semibold text-slate-600 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                openPreview(row);
              }}
            >
              Anteprima
            </button>
          ) : null}
          {row.request_id ? (
            <button
              type="button"
              className="text-xs font-semibold text-teal-700 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                onOpenRequest?.(row.request_id);
              }}
            >
              Apri
            </button>
          ) : (
            <button
              type="button"
              className="text-xs font-semibold text-teal-700 hover:underline"
              onClick={(event) => {
                event.stopPropagation();
                openImport(row);
              }}
            >
              Importa
            </button>
          )}
        </span>
      ),
    },
  ];

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Esami sul server Orthanc</h2>
          <p className="text-xs text-slate-500">
            Studi DICOM ricevuti da modalità e PACS. Importa uno studio per refertarlo in
            OpenCare: comparirà anche in Referti dopo la firma.
          </p>
        </div>
        <Button variant="secondary" onClick={() => studies.reload()}>
          Aggiorna elenco
        </Button>
      </div>

      {imported ? (
        <div className="px-4 pt-3">
          <Alert tone="success">
            Studio di {imported.patient} importato come esame da refertare.{" "}
            <button
              type="button"
              className="font-semibold underline"
              onClick={() => onOpenRequest?.(imported.requestId)}
            >
              Apri richiesta
            </button>
          </Alert>
        </div>
      ) : null}

      {studies.error ? (
        <div className="p-4">
          <ErrorAlert error={studies.error} />
        </div>
      ) : null}

      <DataTable
        columns={columns}
        rows={rows}
        loading={studies.loading}
        emptyTitle="Nessuno studio su Orthanc"
        emptyDescription="Gli esami inviati a Orthanc (porta DICOM 11112) compaiono qui dopo l'aggiornamento."
      />

      <Modal
        open={Boolean(preview)}
        title="Anteprima Orthanc"
        description={
          preview?.row
            ? `${preview.row.description || "Studio"} · ${preview.row.patient_name || ""}`
            : ""
        }
        onClose={closePreview}
        size="lg"
        footer={
          <Button variant="secondary" onClick={closePreview}>
            Chiudi
          </Button>
        }
      >
        <div className="flex min-h-48 items-center justify-center rounded-lg bg-slate-100 p-3">
          {preview?.loading ? (
            <p className="text-sm text-slate-500">Caricamento anteprima…</p>
          ) : null}
          {preview?.error ? (
            <Alert tone="error">{describeError(preview.error)}</Alert>
          ) : null}
          {preview?.url ? (
            <img
              src={preview.url}
              alt="Anteprima dello studio Orthanc"
              className="max-h-[65vh] max-w-full rounded object-contain shadow"
            />
          ) : null}
        </div>
        <p className="mt-2 text-xs text-slate-500">
          È l'anteprima della prima immagine dello studio. Le immagini complete restano su
          Orthanc.
        </p>
      </Modal>

      <Modal
        open={Boolean(importRow)}
        title="Importa studio in Radiologia"
        description={
          importRow
            ? `${importRow.description || "Studio"} · ${importRow.patient_name || importRow.patient_id || ""} · ${studyWhen(importRow)}`
            : ""
        }
        onClose={() => setImportRow(null)}
        size="lg"
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => setImportRow(null)}
              disabled={importBusy}
            >
              Annulla
            </Button>
            <Button
              onClick={submitImport}
              disabled={importBusy || !importPatient || !importExamId}
            >
              {importBusy ? "Importazione…" : "Importa esame"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          {importError ? <Alert tone="error">{describeError(importError)}</Alert> : null}
          <div>
            <span className="field-label">Paziente in OpenCare</span>
            <PatientSearchInput selected={importPatient} onSelect={setImportPatient} />
            <p className="mt-1 text-xs text-slate-500">
              Scegli il paziente corrispondente in anagrafica. Il nome sul server DICOM
              può essere diverso.
            </p>
          </div>
          <div>
            <label className="field-label" htmlFor="orthanc-exam">
              Voce del nomenclatore
            </label>
            <select
              id="orthanc-exam"
              className="field-input"
              value={importExamId}
              onChange={(event) => setImportExamId(event.target.value)}
            >
              <option value="">— Selezionare —</option>
              {examList.map((exam) => (
                <option key={exam.id} value={exam.id}>
                  {exam.modality} · {exam.name} ({exam.code})
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-slate-500">
              L'esame viene creato come già eseguito, pronto per la refertazione.
            </p>
          </div>
        </div>
      </Modal>
    </Card>
  );
}
