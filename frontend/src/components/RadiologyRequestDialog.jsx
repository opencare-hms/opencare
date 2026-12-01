// SPDX-License-Identifier: AGPL-3.0-or-later
import { useEffect, useState } from "react";

import { api, describeError, request } from "../lib/api.js";
import Modal from "./Modal.jsx";
import PatientSearchInput from "./PatientSearchInput.jsx";
import { Alert, Button } from "./ui.jsx";

export const MODALITY_LABELS = {
  RX: "Radiografia",
  CT: "TC",
  MR: "RM",
  US: "Ecografia",
  MAMMO: "Mammografia",
  OTHER: "Altro",
};

export const PRIORITY_LABELS = {
  ROUTINE: "Routine",
  URGENT: "Urgente",
  STAT: "Immediato",
};

/**
 * Richiesta di esame radiologico da qualunque contesto clinico.
 *
 * Se ``patientId`` è valorizzato il paziente è fissato (PS, ricovero,
 * cartella), altrimenti si sceglie con la ricerca anagrafica. ``encounterId``
 * ed ``erAccessId`` legano la richiesta al contesto di cura così l'esame
 * compare nella scheda del ricovero e nel registro del PS.
 */
export default function RadiologyRequestDialog({
  open,
  onClose,
  onCreated,
  patientId,
  patientName,
  encounterId,
  erAccessId,
  originLabel,
}) {
  const [exams, setExams] = useState([]);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [examId, setExamId] = useState("");
  const [priority, setPriority] = useState("ROUTINE");
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open) return;
    setSelectedPatient(null);
    setExamId("");
    setPriority(erAccessId ? "URGENT" : "ROUTINE");
    setQuestion("");
    setError(null);
    request("/radiology/exams?active_only=true")
      .then((rows) => setExams(Array.isArray(rows) ? rows : []))
      .catch(setError);
  }, [open, erAccessId]);

  const chosenPatient = patientId || selectedPatient?.id;
  const exam = exams.find((item) => item.id === examId) ?? null;

  async function submit(event) {
    event.preventDefault();
    setError(null);
    if (!chosenPatient) {
      setError(new Error("Selezionare il paziente."));
      return;
    }
    if (!examId) {
      setError(new Error("Selezionare l'esame dal catalogo."));
      return;
    }
    setBusy(true);
    try {
      const payload = {
        patient_id: chosenPatient,
        exam_id: examId,
        priority,
      };
      if (question.trim()) payload.clinical_question = question.trim();
      if (encounterId) payload.encounter_id = encounterId;
      if (erAccessId) payload.er_access_id = erAccessId;
      const created = await api.post("/radiology/requests", payload);
      onCreated?.(created);
      onClose();
    } catch (caught) {
      setError(caught);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      title="Richiedi esame radiologico"
      description={
        originLabel
          ? `La richiesta sarà collegata a ${originLabel}.`
          : "La richiesta entra nella worklist del reparto di radiologia."
      }
      onClose={busy ? () => {} : onClose}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Annulla
          </Button>
          <Button type="submit" form="radiology-request-form" disabled={busy}>
            {busy ? "Invio…" : "Invia richiesta"}
          </Button>
        </>
      }
    >
      <form id="radiology-request-form" onSubmit={submit} className="space-y-3">
        {patientId ? (
          <div>
            <span className="field-label">Paziente</span>
            <p className="rounded-lg border border-teal-200 bg-teal-50/60 px-3 py-2 text-sm font-medium text-slate-900">
              {patientName || "Paziente selezionato"}
            </p>
          </div>
        ) : (
          <PatientSearchInput selected={selectedPatient} onSelect={setSelectedPatient} />
        )}

        <div>
          <label className="field-label" htmlFor="radiology-exam">
            Esame
          </label>
          <select
            id="radiology-exam"
            className="field-input"
            value={examId}
            onChange={(event) => setExamId(event.target.value)}
            required
          >
            <option value="">— Scegli dal catalogo —</option>
            {exams.map((item) => (
              <option key={item.id} value={item.id}>
                {item.modality} · {item.name} ({item.duration_minutes} min)
              </option>
            ))}
          </select>
          {exam?.preparation ? (
            <p className="mt-1 rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-800">
              Preparazione: {exam.preparation}
            </p>
          ) : null}
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="field-label" htmlFor="radiology-priority">
              Priorità clinica
            </label>
            <select
              id="radiology-priority"
              className="field-input"
              value={priority}
              onChange={(event) => setPriority(event.target.value)}
            >
              {Object.entries(PRIORITY_LABELS).map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </select>
          </div>
          <div>
            <span className="field-label">Contesto</span>
            <p className="field-input bg-slate-50 text-slate-600">
              {originLabel ?? "Ambulatorio / esterno"}
            </p>
          </div>
        </div>

        <div>
          <label className="field-label" htmlFor="radiology-question">
            Quesito clinico
          </label>
          <textarea
            id="radiology-question"
            className="field-input min-h-20"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Es. sospetta frattura del radio distale, trauma recente…"
          />
        </div>

        {exam?.contrast_required ? (
          <Alert tone="warning">
            L'esame prevede mezzo di contrasto: verificare funzione renale e allergie
            prima dell'esecuzione.
          </Alert>
        ) : null}

        {error ? <Alert tone="error">{describeError(error)}</Alert> : null}
      </form>
    </Modal>
  );
}
