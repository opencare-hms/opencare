# SPDX-License-Identifier: AGPL-3.0-or-later
"""Enumerazioni di dominio (fonte unica per CHECK, modelli e API).

I valori sono stringhe maiuscole: finiscono in colonne ``TEXT`` con
``CHECK ... IN (...)`` (docs/02-data-model.md §1) e non vengono mai tradotti.
"""

from __future__ import annotations

from typing import Final

PATIENT_STATUSES: Final = ("ACTIVE", "MERGED", "ANONYMIZED", "DECEASED")
SEX_VALUES: Final = ("M", "F", "X", "U")
BLOOD_GROUPS: Final = ("0+", "0-", "A+", "A-", "B+", "B-", "AB+", "AB-", "UNKNOWN")
IDENTIFIER_KINDS: Final = (
    "FISCAL_CODE",
    "HEALTH_CARD",
    "STP",
    "ENI",
    "PASSPORT",
    "OTHER",
)
ALERT_KINDS: Final = (
    "ALLERGY",
    "INFECTION_ISOLATION",
    "FALL_RISK",
    "DNR",
    "IDENTITY_UNCONFIRMED",
    "PREGNANCY",
    "ANTICOAGULATION",
)
ALERT_SEVERITIES: Final = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
CONSENT_KINDS: Final = (
    "TREATMENT",
    "DATA_PROCESSING",
    "IMAGE_USE",
    "RESEARCH",
    "TELEMEDICINE",
    "OTHER",
)
LOCATION_TYPES: Final = (
    "NONE",
    "IN_ER",
    "IN_OUTPATIENT",
    "WAITING_EXAM",
    "ADMITTED",
    "IN_OPERATING_THEATRE",
    "IN_INTENSIVE_CARE",
    "DISCHARGE_PENDING",
    "DISCHARGED",
    "TRANSFERRED",
    "DECEASED",
)
CLINICAL_CONDITIONS: Final = ("STABLE", "OBSERVATION", "CRITICAL")

# --- ADT (Fase 3) --------------------------------------------------------
ENCOUNTER_TYPES: Final = ("INPATIENT", "ER", "OUTPATIENT")
ENCOUNTER_STATUSES: Final = ("OPEN", "CLOSED", "CANCELLED")
ADMISSION_TYPES: Final = (
    "ORDINARY",
    "DAY_HOSPITAL",
    "URGENCY",
    "FROM_ER",
    "TRANSFER_IN",
)
ADMISSION_SOURCES: Final = ("ER", "OUTPATIENT", "DIRECT", "TRANSFER")
DISCHARGE_OUTCOMES: Final = ("HOME", "TRANSFER", "DECEASED", "VOLUNTARY", "AGAINST_ADVICE")
SDO_STATUSES: Final = ("DRAFT", "COMPLETE", "EXCLUDED")
CODING_SYSTEMS: Final = ("ICD10", "ICD9CM")
DIAGNOSIS_KINDS: Final = ("PRIMARY", "SECONDARY", "COMPLICATION", "COMORBIDITY")
INTERVENTION_OUTCOMES: Final = ("COMPLETED", "PARTIAL", "ABANDONED")
NOTE_TYPES: Final = ("ADMISSION", "PROGRESS", "CONSULT", "PROCEDURE", "NURSING", "DISCHARGE")
OBSERVATION_KINDS: Final = (
    "VITAL_SIGNS",
    "PAIN",
    "GCS",
    "NEWS2",
    "GLUCOSE",
    "WEIGHT",
    "HEIGHT",
    "URINE_OUTPUT",
)
OBSERVATION_CONTEXTS: Final = ("ADMISSION", "WARD", "ER", "OPD")
SHIFTS: Final = ("DAY", "NIGHT")
BED_STATUSES: Final = ("FREE", "OCCUPIED", "BLOCKED")

# --- Pronto Soccorso (Fase 4) -------------------------------------------
ER_STATES: Final = (
    "REGISTERED",
    "WAITING_TRIAGE",
    "TRIAGED",
    "IN_VISIT",
    "IN_TREATMENT",
    "WAITING_EXAMS",
    "WAITING_CONSULT",
    "IN_OBSERVATION",
    "WAITING_ADMISSION",
    "ADMITTED",
    "DISCHARGED",
    "TRANSFERRED",
    "LEFT_BEFORE_VISIT",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "DECEASED",
)
ER_TERMINAL_STATES: Final = (
    "ADMITTED",
    "DISCHARGED",
    "TRANSFERRED",
    "LEFT_BEFORE_VISIT",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "DECEASED",
)
ER_ACTIVE_CARE_STATES: Final = (
    "IN_VISIT",
    "IN_TREATMENT",
    "WAITING_EXAMS",
    "WAITING_CONSULT",
    "IN_OBSERVATION",
    "WAITING_ADMISSION",
)
ER_ARRIVAL_MODES: Final = ("WALK_IN", "AMBULANCE", "REFERRAL", "POLICE", "OTHER")
ER_ACCESS_SOURCES: Final = ("ONLINE", "OFFLINE")
TRIAGE_COLORS: Final = ("RED", "ORANGE", "BLUE", "GREEN", "WHITE")
ER_NOTE_TYPES: Final = ("MEDICAL", "NURSING", "PROCEDURE", "COMMUNICATION")
ER_CLOSURE_OUTCOMES: Final = (
    "DISCHARGED",
    "LEFT_BEFORE_VISIT",
    "LEFT_DURING_CARE",
    "REFUSED_CARE",
    "TRANSFERRED",
    "DECEASED",
)
ER_CONSULTATION_STATUSES: Final = ("REQUESTED", "ANSWERED")
TRIAGE_RULE_OPERATORS: Final = ("gte", "gt", "lte", "lt", "eq", "neq", "in")
ROOM_KINDS: Final = ("WARD", "OBI", "BOX", "ISOLATION", "TRAUMA")

# --- Refertazione (Fase 5) -----------------------------------------------
REPORT_STATUSES: Final = (
    "DRAFT",
    "IN_VALIDATION",
    "VALIDATED",
    "SIGNED",
    "RECTIFIED",
    "CANCELLED",
)
REPORT_KINDS: Final = (
    "RADIOLOGY",
    "LABORATORY",
    "OUTPATIENT",
    "ER",
    "DISCHARGE",
    "SURGERY",
    "GENERAL",
)
SIGNATURE_METHODS: Final = ("SIMPLE", "OTP", "FEA")

# --- Documenti e modulistica (Fase 6) -------------------------------------
DOCUMENT_STATUSES: Final = ("DRAFT", "ISSUED", "SIGNED", "RECTIFIED", "CANCELLED")
DOCUMENT_KINDS: Final = (
    "CONSENT",
    "DISCHARGE_LETTER",
    "SICK_LEAVE",
    "REFERRAL",
    "TRANSFER",
    "OTHER",
)
DOCUMENT_TEMPLATE_CATEGORIES: Final = ("CLINICAL", "ADMINISTRATIVE", "CONSENT")
DELIVERY_CHANNELS: Final = ("PRINT", "DOWNLOAD", "EMAIL", "PORTAL")
HASH_ALGORITHMS: Final = ("SHA-256",)
ARTIFACT_KINDS: Final = ("PDF",)

# --- Burocrazia, protocollo, flussi (Fase 7) -----------------------------
FLOW_TYPES: Final = ("SDO", "ER_ACCESSI", "VACCINAZIONI", "MORBILITA")
FLOW_STATUSES: Final = ("DRAFT", "VALIDATED", "CLOSED")
FLOW_FORMATS: Final = ("CSV", "XML")
FLOW_ISSUE_SEVERITIES: Final = ("ERROR", "WARNING")
NOTIFICATION_KINDS: Final = (
    "INFECTIOUS_DISEASE",
    "INAIL",
    "JUDICIAL",
    "VIOLENCE",
    "OTHER",
)
NOTIFICATION_STATUSES: Final = ("DRAFT", "SENT", "ACKNOWLEDGED", "CANCELLED")
DEADLINE_KINDS: Final = (
    "NOTIFICATION",
    "KIT_CHECK",
    "SDO",
    "VACCINATION",
    "OTHER",
)
DEADLINE_STATUSES: Final = ("OPEN", "DONE", "CANCELLED")
ARCHIVE_STATUSES: Final = ("ACTIVE", "ARCHIVED", "PENDING_DISPOSAL", "DISPOSED")
RETENTION_ACTIONS: Final = ("DELETE", "ANONYMIZE", "REVIEW")

# --- Ambulatorio e agenda (Fase 9) ----------------------------------------
APPOINTMENT_STATUSES: Final = (
    "SCHEDULED",
    "CHECKED_IN",
    "IN_PROGRESS",
    "COMPLETED",
    "CANCELLED",
    "NO_SHOW",
)
SLOT_STATUSES: Final = ("FREE", "BOOKED", "BLOCKED", "CANCELLED")
QUEUE_STATUSES: Final = ("WAITING", "CALLED", "IN_PROGRESS", "DONE", "CANCELLED")
PRESCRIPTION_KINDS: Final = ("DRUG", "EXAM", "REFERRAL", "CERTIFICATE")
PRESCRIPTION_STATUSES: Final = ("ISSUED", "CANCELLED")

# --- Laboratorio e diagnostica (Fase 10) ---------------------------------
SERVICE_REQUEST_KINDS: Final = ("LAB", "IMAGING", "CONSULTATION", "PROCEDURE")
SERVICE_REQUEST_PRIORITIES: Final = ("ROUTINE", "URGENT", "STAT")
SERVICE_REQUEST_STATUSES: Final = (
    "REQUESTED",
    "ACCEPTED",
    "COLLECTED",
    "IN_PROGRESS",
    "RESULTED",
    "VALIDATED",
    "DELIVERED",
    "CANCELLED",
)
LAB_RESULT_TYPES: Final = ("NUMERIC", "TEXT", "BOOLEAN")
LAB_FLAGS: Final = ("NORMAL", "LOW", "HIGH", "CRITICAL_LOW", "CRITICAL_HIGH")
IMAGING_MODALITIES: Final = ("RX", "CT", "MR", "US", "MAMMO", "OTHER")

# --- Farmacia e magazzino (Fase 11) --------------------------------------
PHARMACY_ITEM_KINDS: Final = ("DRUG", "DEVICE", "SUPPLY", "REAGENT")
PHARMACY_LOT_STATUSES: Final = ("ACTIVE", "QUARANTINE", "EXPIRED", "EXHAUSTED")
STOCK_MOVEMENT_TYPES: Final = (
    "RECEIPT",
    "ISSUE_DEPARTMENT",
    "ISSUE_PATIENT",
    "ISSUE_ER",
    "RETURN",
    "DISPOSAL_EXPIRED",
    "ADJUSTMENT_INVENTORY",
)

# --- Materno-infantile e vaccinazioni (Fase 12) --------------------------
PREGNANCY_STATUSES: Final = ("ACTIVE", "DELIVERED", "MISCARRIAGE", "TERMINATED", "CLOSED")
PREGNANCY_RISK_LEVELS: Final = ("LOW", "MEDIUM", "HIGH")
DELIVERY_MODES: Final = ("VAGINAL", "OPERATIVE", "CESAREAN", "OTHER")
NEWBORN_OUTCOMES: Final = ("ALIVE", "STILLBIRTH", "DECEASED")
VACCINATION_CERTIFICATE_KINDS: Final = ("VACCINATION", "EXEMPTION", "INTERNATIONAL")

# --- Screening oncologici (Fase 15) --------------------------------------
SCREENING_KINDS: Final = (
    "CERVICAL",
    "MAMMOGRAPHY",
    "COLORECTAL",
    "CARDIOVASCULAR",
    "OTHER",
)
SCREENING_INVITATION_TYPES: Final = ("ROUTINE", "RECALL", "REMINDER")
SCREENING_INVITATION_STATUSES: Final = (
    "PLANNED",
    "SENT",
    "BOOKED",
    "PERFORMED",
    "REFUSED",
    "NO_SHOW",
    "CLOSED",
)
SCREENING_OUTCOMES: Final = ("NEGATIVE", "POSITIVE", "INADEQUATE", "REFUSED", "NO_SHOW")
SCREENING_SECOND_LEVEL_OUTCOMES: Final = (
    "NEGATIVE",
    "BENIGN",
    "MALIGNANT",
    "INADEQUATE",
    "OTHER",
)
SCREENING_EXCLUSION_KINDS: Final = ("TEMPORARY", "PERMANENT")

# --- Blocco operatorio (Fase 15) -----------------------------------------
SURGERY_SESSION_STATUSES: Final = ("PLANNED", "IN_PROGRESS", "CLOSED", "CANCELLED")
SURGERY_PROCEDURE_STATUSES: Final = ("PLANNED", "IN_PROGRESS", "COMPLETED", "CANCELLED")
SURGERY_URGENCIES: Final = ("ELECTIVE", "URGENT", "EMERGENCY")
SURGERY_ANESTHESIA_TYPES: Final = ("NONE", "LOCAL", "SEDATION", "SPINAL", "GENERAL", "OTHER")

# --- Prestazioni sanitarie (Fase 16) --------------------------------------
PROCEDURE_CATEGORIES: Final = (
    "VISIT",
    "DIAGNOSTIC",
    "LAB",
    "SURGERY",
    "THERAPY",
    "REHABILITATION",
    "NURSING",
    "OTHER",
)

# --- Degenze specialistiche: consulenze, terapia, score, blocco operatorio ---
CONSULTATION_STATUSES: Final = ("REQUESTED", "DONE", "CANCELLED")
THERAPY_ADMIN_STATUSES: Final = ("GIVEN", "REFUSED", "OMITTED")
SCORE_KINDS: Final = ("SOFA", "NEWS2")
SURGERY_COUNT_KINDS: Final = ("INSTRUMENT", "SPONGE", "NEEDLE")

# Scopi della numerazione progressiva (``sequence_counters.scope``).
SEQUENCE_SCOPES: Final = (
    "CHART",
    "PROVISIONAL",
    "ER_ACCESS",
    "DOCUMENT",
    "CERT",
    "VERB",
    "SDO",
    "PS",
    "INVOICE",
    "RECEIPT",
)


def sql_in(column: str, values: tuple[str, ...]) -> str:
    """Restituisce la clausola ``column IN ('A', 'B')`` per un CHECK SQLite."""
    joined = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({joined})"
