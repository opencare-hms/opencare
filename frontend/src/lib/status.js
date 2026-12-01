// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Vocabolario di dominio condiviso: etichette italiane e colori per stati,
 * codici di triage e ruoli. I valori grezzi restano quelli dell'API.
 */

export const TRIAGE = {
  RED: { label: "Rosso", chip: "bg-red-600 text-white", ring: "ring-red-600" },
  ORANGE: { label: "Arancione", chip: "bg-orange-500 text-white", ring: "ring-orange-500" },
  BLUE: { label: "Azzurro", chip: "bg-sky-600 text-white", ring: "ring-sky-600" },
  GREEN: { label: "Verde", chip: "bg-emerald-600 text-white", ring: "ring-emerald-600" },
  WHITE: { label: "Bianco", chip: "bg-slate-200 text-slate-700", ring: "ring-slate-300" },
};

export const TRIAGE_ORDER = ["RED", "ORANGE", "BLUE", "GREEN", "WHITE"];

export const ER_STATES = {
  REGISTERED: { label: "Registrato", tone: "bg-slate-100 text-slate-700" },
  WAITING_TRIAGE: { label: "In attesa di triage", tone: "bg-amber-100 text-amber-900" },
  TRIAGED: { label: "Triage eseguito", tone: "bg-sky-100 text-sky-900" },
  IN_VISIT: { label: "In visita", tone: "bg-indigo-100 text-indigo-900" },
  IN_TREATMENT: { label: "In trattamento", tone: "bg-indigo-100 text-indigo-900" },
  WAITING_EXAMS: { label: "In attesa esami", tone: "bg-violet-100 text-violet-900" },
  WAITING_CONSULT: { label: "In attesa consulenza", tone: "bg-violet-100 text-violet-900" },
  IN_OBSERVATION: { label: "In osservazione", tone: "bg-teal-100 text-teal-900" },
  WAITING_ADMISSION: { label: "In attesa ricovero", tone: "bg-orange-100 text-orange-900" },
  ADMITTED: { label: "Ricoverato", tone: "bg-emerald-100 text-emerald-900" },
  DISCHARGED: { label: "Dimesso", tone: "bg-emerald-100 text-emerald-900" },
  TRANSFERRED: { label: "Trasferito", tone: "bg-slate-100 text-slate-700" },
  LEFT_BEFORE_VISIT: { label: "Allontanato prima della visita", tone: "bg-slate-100 text-slate-700" },
  LEFT_DURING_CARE: { label: "Allontanato durante le cure", tone: "bg-slate-100 text-slate-700" },
  REFUSED_CARE: { label: "Rifiuto cure", tone: "bg-slate-100 text-slate-700" },
  DECEASED: { label: "Deceduto", tone: "bg-slate-800 text-white" },
};

export const ER_TERMINAL = [
  "ADMITTED",
  "DISCHARGED",
  "TRANSFERRED",
  "LEFT_BEFORE_VISIT",
  "LEFT_DURING_CARE",
  "REFUSED_CARE",
  "DECEASED",
];

// Transizioni ammesse dal grafo di stato del PS (allineato a
// opencare/domain/er.py). Gli esiti di chiusura passano da "Chiudi accesso".
export const ER_TRANSITIONS = {
  REGISTERED: ["WAITING_TRIAGE", "LEFT_BEFORE_VISIT", "REFUSED_CARE"],
  WAITING_TRIAGE: ["TRIAGED", "LEFT_BEFORE_VISIT", "REFUSED_CARE"],
  TRIAGED: [
    "IN_VISIT",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_BEFORE_VISIT",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  IN_VISIT: [
    "IN_TREATMENT",
    "WAITING_EXAMS",
    "WAITING_CONSULT",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  IN_TREATMENT: [
    "WAITING_EXAMS",
    "WAITING_CONSULT",
    "IN_OBSERVATION",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  WAITING_EXAMS: [
    "IN_VISIT",
    "IN_TREATMENT",
    "WAITING_CONSULT",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  WAITING_CONSULT: [
    "IN_VISIT",
    "IN_TREATMENT",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  IN_OBSERVATION: [
    "IN_TREATMENT",
    "WAITING_ADMISSION",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  WAITING_ADMISSION: [
    "ADMITTED",
    "IN_TREATMENT",
    "DISCHARGED",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
  ],
  ADMITTED: [],
  DISCHARGED: [],
  TRANSFERRED: [],
  LEFT_BEFORE_VISIT: [],
  LEFT_DURING_CARE: [],
  REFUSED_CARE: [],
  DECEASED: [],
};

/** Stati raggiungibili con una transizione (esclusi gli esiti di chiusura). */
export function erNextStates(state) {
  return (ER_TRANSITIONS[state] ?? []).filter(
    (target) => !ER_TERMINAL.includes(target),
  );
}

/** Esiti di chiusura ammessi dallo stato corrente. */
export function erClosureOutcomes(state) {
  return (ER_TRANSITIONS[state] ?? []).filter(
    (target) => ER_TERMINAL.includes(target) && target !== "ADMITTED",
  );
}

export const ARRIVAL_MODES = {
  WALK_IN: "Accesso autonomo",
  AMBULANCE: "Ambulanza",
  REFERRAL: "Inviato da medico",
  POLICE: "Forze dell'ordine",
  OTHER: "Altro",
};

export const PATIENT_STATUS = {
  ACTIVE: { label: "Attivo", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  MERGED: { label: "Unito", tone: "bg-slate-100 text-slate-600 ring-slate-200" },
  ANONYMIZED: { label: "Anonimizzato", tone: "bg-violet-50 text-violet-700 ring-violet-200" },
  DECEASED: { label: "Deceduto", tone: "bg-slate-800 text-white ring-slate-700" },
};

export const ADMISSION_STATE = {
  ACTIVE: { label: "In reparto", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  OPEN: { label: "Aperto", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  DISCHARGED: { label: "Dimesso", tone: "bg-slate-100 text-slate-600 ring-slate-200" },
  CLOSED: { label: "Chiuso", tone: "bg-slate-100 text-slate-600 ring-slate-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
};

export const ADMISSION_TYPES = {
  ORDINARY: "Ordinario",
  DAY_HOSPITAL: "Day hospital",
  URGENCY: "Urgenza",
  FROM_ER: "Da pronto soccorso",
  TRANSFER_IN: "Trasferimento in entrata",
};

export const BED_STATUS = {
  FREE: { label: "Libero", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200", dot: "bg-emerald-500" },
  OCCUPIED: { label: "Occupato", tone: "bg-sky-50 text-sky-700 ring-sky-200", dot: "bg-sky-500" },
  BLOCKED: { label: "Bloccato", tone: "bg-rose-50 text-rose-700 ring-rose-200", dot: "bg-rose-500" },
};

export const REPORT_STATUS = {
  DRAFT: { label: "Bozza", tone: "bg-slate-100 text-slate-700 ring-slate-200" },
  IN_VALIDATION: { label: "In validazione", tone: "bg-amber-50 text-amber-800 ring-amber-200" },
  VALIDATED: { label: "Validato", tone: "bg-sky-50 text-sky-700 ring-sky-200" },
  SIGNED: { label: "Firmato", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  RECTIFIED: { label: "Rettificato", tone: "bg-violet-50 text-violet-700 ring-violet-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
};

export const DOCUMENT_STATUS = {
  DRAFT: { label: "Bozza", tone: "bg-slate-100 text-slate-700 ring-slate-200" },
  ISSUED: { label: "Emesso", tone: "bg-sky-50 text-sky-700 ring-sky-200" },
  SIGNED: { label: "Firmato", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  RECTIFIED: { label: "Rettificato", tone: "bg-violet-50 text-violet-700 ring-violet-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
};

export const LAB_STATUS = {
  REQUESTED: { label: "Richiesto", tone: "bg-slate-100 text-slate-700 ring-slate-200" },
  ACCEPTED: { label: "Accettato", tone: "bg-sky-50 text-sky-700 ring-sky-200" },
  COLLECTED: { label: "Raccolto", tone: "bg-cyan-50 text-cyan-700 ring-cyan-200" },
  IN_PROGRESS: { label: "In esecuzione", tone: "bg-amber-50 text-amber-800 ring-amber-200" },
  RESULTED: { label: "Refertato", tone: "bg-violet-50 text-violet-700 ring-violet-200" },
  VALIDATED: { label: "Validato", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  DELIVERED: { label: "Consegnato", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
};

export const APPOINTMENT_STATUS = {
  SCHEDULED: { label: "Prenotato", tone: "bg-sky-50 text-sky-700 ring-sky-200" },
  CHECKED_IN: { label: "Accettato", tone: "bg-amber-50 text-amber-800 ring-amber-200" },
  IN_PROGRESS: { label: "In corso", tone: "bg-indigo-50 text-indigo-700 ring-indigo-200" },
  COMPLETED: { label: "Completato", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
  NO_SHOW: { label: "Non presentato", tone: "bg-slate-100 text-slate-600 ring-slate-200" },
};

export const SLOT_STATUS = {
  FREE: { label: "Libero", tone: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  BOOKED: { label: "Prenotato", tone: "bg-sky-50 text-sky-700 ring-sky-200" },
  BLOCKED: { label: "Bloccato", tone: "bg-slate-100 text-slate-600 ring-slate-200" },
  CANCELLED: { label: "Annullato", tone: "bg-rose-50 text-rose-700 ring-rose-200" },
};

export const LOCATION_TYPES = {
  NONE: "Nessuna",
  IN_ER: "In pronto soccorso",
  IN_OUTPATIENT: "In ambulatorio",
  WAITING_EXAM: "In attesa di esame",
  ADMITTED: "Ricoverato",
  IN_OPERATING_THEATRE: "In sala operatoria",
  IN_INTENSIVE_CARE: "In terapia intensiva",
  DISCHARGE_PENDING: "In attesa di dimissione",
  DISCHARGED: "Dimesso",
  TRANSFERRED: "Trasferito",
  DECEASED: "Deceduto",
};

export const CLINICAL_CONDITIONS = {
  STABLE: { label: "Stabile", tone: "bg-emerald-50 text-emerald-700" },
  OBSERVATION: { label: "Da osservare", tone: "bg-amber-50 text-amber-800" },
  CRITICAL: { label: "Critico", tone: "bg-rose-50 text-rose-700" },
};

export const ALERT_KINDS = {
  ALLERGY: "Allergia",
  INFECTION_ISOLATION: "Isolamento infettivo",
  FALL_RISK: "Rischio caduta",
  DNR: "Non rianimare",
  IDENTITY_UNCONFIRMED: "Identità non confermata",
  PREGNANCY: "Gravidanza",
  ANTICOAGULATION: "Anticoagulazione",
};

export const ALERT_SEVERITY = {
  LOW: { label: "Bassa", tone: "bg-slate-100 text-slate-600" },
  MEDIUM: { label: "Media", tone: "bg-amber-50 text-amber-800" },
  HIGH: { label: "Alta", tone: "bg-orange-50 text-orange-800" },
  CRITICAL: { label: "Critica", tone: "bg-rose-50 text-rose-700" },
};

export const CONSENT_KINDS = {
  TREATMENT: "Trattamento",
  DATA_PROCESSING: "Trattamento dati",
  IMAGE_USE: "Uso immagini",
  RESEARCH: "Ricerca",
  TELEMEDICINE: "Telemedicina",
  OTHER: "Altro",
};

export const SEX_LABELS = { M: "Maschio", F: "Femmina", X: "Altro", U: "Non noto" };

export function label(map, value, fallback) {
  if (!value) return fallback ?? "—";
  return map?.[value]?.label ?? map?.[value] ?? value;
}

export function tone(map, value, fallback) {
  return map?.[value]?.tone ?? fallback ?? "bg-slate-100 text-slate-600 ring-slate-200";
}
