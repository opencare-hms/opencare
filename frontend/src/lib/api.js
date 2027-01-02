// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Client HTTP dell'API OpenCare.
 *
 * Il token di accesso resta solo in memoria: la sessione viene ricostruita al
 * caricamento della pagina dal cookie di refresh (HttpOnly) tramite /auth/refresh.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
const CSRF_COOKIE = "opencare_csrf";

let accessToken = null;
let csrfToken = null;
let expiredHandler = () => {};
let refreshInFlight = null;

export class ApiError extends Error {
  constructor(status, payload) {
    const detail = payload?.error ?? {};
    const validation = Array.isArray(payload?.detail) ? payload.detail : [];
    super(detail.code ?? validation[0]?.msg ?? `http.${status}`);
    this.name = "ApiError";
    this.status = status;
    this.code = detail.code ?? `http.${status}`;
    this.params = detail.params ?? {};
    this.details = Array.isArray(detail.details) ? detail.details : [];
    // Errori di validazione Pydantic: hanno `detail` con loc/msg, non un codice.
    this.validation = validation.map((item) => ({
      loc: Array.isArray(item?.loc) ? item.loc : [],
      msg: item?.msg ?? String(item),
    }));
    this.requestId = detail.request_id ?? null;
  }
}

const MESSAGES = {
  "auth.invalid_credentials": "Codice struttura, nome utente o password non corretti.",
  "auth.structure_unknown": "Codice struttura non valido.",
  "auth.account_disabled": "Account disabilitato: contattare l'amministratore.",
  "auth.session_expired": "Sessione scaduta: effettuare di nuovo l'accesso.",
  "auth.session_revoked": "Sessione revocata: effettuare di nuovo l'accesso.",
  "auth.session_not_found": "Sessione non trovata: effettuare di nuovo l'accesso.",
  "auth.invalid_refresh": "Sessione scaduta: effettuare di nuovo l'accesso.",
  "auth.refresh_reused": "Sessione revocata per sicurezza: effettuare di nuovo l'accesso.",
  "auth.invalid_token": "Sessione scaduta: effettuare di nuovo l'accesso.",
  "auth.missing_token": "Accesso richiesto.",
  "auth.required": "Accesso richiesto.",
  "auth.forbidden": "Non hai i permessi per questa operazione.",
  "auth.csrf_invalid": "Richiesta rifiutata: token CSRF non valido.",
  "auth.origin_forbidden": "Origine non ammessa dal server.",
  "auth.current_password_invalid": "La password attuale non è corretta.",
  "auth.password_unchanged": "La nuova password deve essere diversa da quella attuale.",
  // Screening oncologici
  "screening.program_code_required": "Indicare il codice del programma.",
  "screening.program_exists": "Esiste già un programma con questo codice.",
  "screening.kind_invalid": "Tipo di screening non valido.",
  "screening.age_invalid": "Età fuori intervallo.",
  "screening.age_range_invalid": "L'età massima deve essere maggiore dell'età minima.",
  "screening.target_sex_invalid": "Sesso bersaglio non valido.",
  "screening.interval_invalid": "Intervallo di richiamo non valido (1–120 mesi).",
  "screening.program_not_found": "Programma di screening non trovato.",
  "screening.program_inactive": "Il programma è disattivato.",
  "screening.max_new_invalid": "Numero massimo di inviti non valido (1–1000).",
  "screening.invitation_not_found": "Invito non trovato.",
  "screening.invitation_not_planned": "L'invito non è in stato pianificato.",
  "screening.invitation_not_sent": "L'invito non è stato ancora inviato.",
  "screening.invitation_not_bookable": "L'invito non può essere prenotato in questo stato.",
  "screening.invitation_closed": "L'invito è già chiuso.",
  "screening.appointment_required": "Indicare data e ora dell'appuntamento.",
  "screening.outcome_invalid": "Esito non valido.",
  "screening.date_in_future": "La data non può essere nel futuro.",
  "screening.second_level_not_required": "Per questo invito non serve il secondo livello.",
  "screening.second_level_already_recorded": "Il secondo livello è già stato registrato.",
  "screening.second_level_outcome_invalid": "Esito di secondo livello non valido.",
  "screening.exclusion_kind_invalid": "Tipo di esclusione non valido.",
  "screening.exclusion_end_required": "Indicare la data di fine dell'esclusione temporanea.",
  "screening.exclusion_dates_invalid": "La data di fine deve essere successiva a quella di inizio.",
  "screening.exclusion_permanent_no_end": "Un'esclusione definitiva non ha data di fine.",
  "screening.exclusion_already_active": "La persona ha già un'esclusione attiva per questo programma.",

  // Blocco operatorio
  "surgery.session_not_found": "Seduta operatoria non trovata.",
  "surgery.session_not_open": "La seduta non è aperta.",
  "surgery.session_has_open_procedures": "Ci sono ancora {count} interventi aperti nella seduta.",
  "surgery.room_not_found": "Sala operatoria non trovata.",
  "surgery.time_range_invalid": "L'orario di fine deve essere successivo a quello di inizio.",
  "surgery.patient_not_active": "Il paziente non è attivo.",
  "surgery.procedure_name_required": "Indicare il nome dell'intervento.",
  "surgery.urgency_invalid": "Urgenza non valida.",
  "surgery.anesthesia_type_invalid": "Tipo di anestesia non valido.",
  "surgery.asa_invalid": "Classe ASA non valida (1–5).",
  "surgery.count_kind_invalid": "Categoria di conteggio non valida.",
  "surgery.item_name_required": "Indicare la descrizione dell'articolo da conteggiare.",
  "surgery.count_invalid": "I conteggi devono essere numeri interi non negativi.",
  "ward.consultation_not_found": "Consulenza non trovata.",
  "ward.consultation_closed": "La consulenza è già stata chiusa.",
  "ward.therapy_times_invalid": "Orari non validi: usare il formato HH:MM.",
  "ward.therapy_status_invalid": "Stato di somministrazione non valido.",
  "ward.prescription_not_found": "Prescrizione non trovata.",
  "ward.prescription_closed": "La prescrizione è già sospesa.",
  "ward.prescription_times_required": "Indicare almeno un orario di somministrazione.",
  "ward.fluid_values_invalid": "I valori del bilancio idrico devono essere numeri non negativi.",
  "ward.score_kind_invalid": "Tipo di score non valido.",
  "ward.score_inputs_invalid": "Valori dello score non validi.",
  "ward.chat_body_required": "Scrivere un messaggio.",
  "ward.dashboard_widget_invalid": "Riquadro della dashboard non valido.",
  "ward.patient_not_found": "Paziente non trovato.",
  "ward.bulletin_not_found": "Avviso in bacheca non trovato.",
  "ward.bulletin_not_author": "Solo l'autore o un amministratore può eliminare l'avviso.",

  "surgery.procedure_not_found": "Intervento non trovato.",
  "surgery.procedure_not_planned": "L'intervento non è in stato pianificato.",
  "surgery.procedure_not_in_progress": "L'intervento non è in corso.",
  "surgery.procedure_closed": "L'intervento è già chiuso.",
  "surgery.cancel_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "surgery.checklist_phase_invalid": "Fase della check-list non valida.",
  "surgery.checklist_already_done": "La fase {phase} è già stata confermata.",
  "surgery.checklist_order": "Prima va confermata la fase {previous}.",
  "surgery.checklist_phase_state": "La fase {phase} non è possibile nello stato attuale dell'intervento.",
  "surgery.checklist_not_confirmed": "La check-list va confermata.",
  "surgery.checklist_required": "Prima va completata la check-list ({phase}).",
  "surgery.specimens_invalid": "Numero di campioni non valido.",
  "surgery.blood_loss_invalid": "Perdite ematiche non valide.",

  "request.invalid": "Dati non validi: controllare i campi inseriti.",
  "request.not_found": "Risorsa non trovata.",
  "internal.error": "Errore interno del server.",

  // Anagrafica
  "patient.not_found": "Paziente non trovato.",
  "patient.name_required": "Cognome e nome sono obbligatori.",
  "patient.birth_date_future": "La data di nascita non può essere nel futuro.",
  "patient.date_invalid": "Data non valida.",
  "patient.sex_invalid": "Sesso non valido.",
  "patient.blood_group_invalid": "Gruppo sanguigno non valido.",
  "patient.fiscal_code_invalid":
    "Codice fiscale non valido: controllare i 16 caratteri e il carattere di controllo.",
  "patient.identity_not_confirmed":
    "L'identità del paziente non è confermata: confermarla dalla cartella prima di questa operazione.",
  "patient.record_not_editable": "La cartella è nello stato {status} e non può essere modificata.",
  "patient.version_mismatch": "La cartella è stata modificata nel frattempo: ricaricare e riprovare.",
  "patient.field_not_editable": "Campi non modificabili: {fields}.",
  "patient.nothing_to_update": "Nessuna modifica da salvare.",
  "patient.duplicate_suspected":
    "Trovate cartelle simili in anagrafica: confermare per creare comunque un nuovo paziente.",
  "patient.identifier_taken": "Esiste già una cartella con questo identificativo.",
  "patient.identifier_kind_invalid": "Tipo di identificativo non valido.",
  "patient.identifier_invalid": "Identificativo non valido per il tipo selezionato.",
  "patient.identifier_not_found": "Identificativo non trovato.",
  "patient.identifier_already_void": "L'identificativo è già stato annullato.",
  "patient.precondition_required": "Indicare la precondizione richiesta per il cambio di stato.",
  "patient.void_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "patient.close_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "patient.override_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "patient.anonymize_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "patient.merge_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "patient.merge_token_invalid": "Conferma di fusione non valida: ripetere l'anteprima.",
  "patient.merge_not_found": "Fusione non trovata.",
  "patient.merge_already_undone": "La fusione è già stata annullata.",
  "patient.merge_state_inconsistent": "Stato delle cartelle incompatibile con la fusione.",
  "patient.merge_target_already_merged": "La cartella di destinazione è già stata fusa.",
  "patient.already_anonymized": "La cartella è già anonimizzata.",
  "patient.not_provisional": "La cartella non è provvisoria.",
  "patient.consent_kind_invalid": "Tipo di consenso non valido.",
  "patient.consent_not_found": "Consenso non trovato.",
  "patient.alert_kind_invalid": "Tipo di avviso non valido.",
  "patient.alert_severity_invalid": "Gravità dell'avviso non valida.",
  "patient.alert_description_required": "La descrizione dell'avviso è obbligatoria.",
  "patient.alert_not_found": "Avviso non trovato.",
  "patient.alert_already_closed": "L'avviso è già chiuso.",
  "patient.next_of_kin_name_required": "Il nome del contatto di riferimento è obbligatorio.",
  "patient.location_invalid": "Posizione non valida.",
  "patient.condition_invalid": "Condizione non valida.",

  // Ricoveri
  "adt.admission_not_found": "Ricovero non trovato.",
  "adt.admission_closed": "Il ricovero è chiuso.",
  "adt.admission_already_discharged": "Il paziente è già stato dimesso.",
  "adt.patient_already_admitted": "Il paziente risulta già ricoverato.",
  "adt.admission_type_invalid": "Tipo di ricovero non valido.",
  "adt.admission_source_invalid": "Provenienza del ricovero non valida.",
  "adt.er_access_required": "Selezionare l'accesso in pronto soccorso da cui origina il ricovero.",
  "adt.transfer_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "adt.cancel_reason_too_short": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "adt.bed_block_reason_too_short": "Il motivo del blocco è troppo breve (minimo {min_length} caratteri).",
  "adt.bed_not_found": "Letto non trovato.",
  "adt.bed_not_available": "Il letto selezionato non è disponibile.",
  "adt.bed_occupied": "Il letto è già occupato.",
  "adt.bed_blocked": "Il letto è bloccato.",
  "adt.bed_not_blocked": "Il letto non è bloccato.",
  "adt.bed_already_blocked": "Il letto è già bloccato.",
  "adt.bed_already_assigned": "Il paziente ha già un letto assegnato.",
  "adt.bed_department_mismatch": "Il letto appartiene a un altro reparto.",
  "adt.department_not_found": "Reparto non trovato.",
  "adt.room_not_found": "Stanza non trovata.",
  "adt.diagnosis_code_required": "Indicare il codice della diagnosi.",
  "adt.diagnosis_kind_invalid": "Tipo di diagnosi non valido.",
  "procedure.category_invalid": "Categoria di prestazione non valida.",
  "procedure.not_found": "Prestazione non trovata nel catalogo.",
  "procedure.record_not_found": "Prestazione del ricovero non trovata.",
  "adt.intervention_name_required": "Indicare il nome dell'intervento.",
  "adt.intervention_outcome_invalid": "Esito dell'intervento non valido.",
  "adt.surgeon_not_found":
    "Chirurgo non trovato: indicare l'ID utente o lo username di un utente attivo della struttura.",
  "adt.note_type_invalid": "Tipo di nota non valido.",
  "adt.note_body_required": "Il testo della nota è troppo breve.",
  "adt.note_not_found": "Nota non trovata.",
  "adt.observation_kind_invalid": "Tipo di osservazione non valido.",
  "adt.observation_context_invalid": "Contesto dell'osservazione non valido.",
  "adt.observation_values_required": "Inserire almeno un valore dell'osservazione.",
  "adt.observation_value_invalid": "Valore non valido per {field}.",
  "adt.discharge_outcome_invalid": "Esito di dimissione non valido.",
  "adt.discharge_type_not_found": "Tipo di dimissione non trovato.",
  "adt.discharge_diagnosis_required":
    "Per questo esito è obbligatorio il codice ICD-10 di dimissione.",
  "adt.coding_system_invalid": "Sistema di codifica non valido.",
  "adt.date_invalid": "Data non valida.",
  "adt.datetime_invalid": "Data o ora non valida ({field}).",
  "adt.shift_invalid": "Turno non valido.",
  "adt.handover_body_required": "Il testo della consegna è obbligatorio.",
  "adt.encounter_missing": "Visita non trovata.",
  "adt.patient_missing": "Paziente non trovato.",

  // Pronto soccorso
  "er.access_not_found": "Accesso in pronto soccorso non trovato.",
  "er.access_closed": "L'accesso è chiuso.",
  "er.patient_required": "Selezionare un paziente.",
  "er.arrival_mode_invalid": "Modalità di arrivo non valida.",
  "er.triage_required": "Registrare il triage prima di questa operazione.",
  "er.triage_code_required": "Indicare il codice di triage.",
  "er.triage_code_invalid": "Codice di triage non valido.",
  "er.triage_wrong_state":
    "Il triage non è modificabile in questo stato: ricaricare la scheda dell'accesso.",
  "er.triage_override_reason_required":
    "Il codice assegnato ({assigned}) differisce da quello suggerito ({suggested}): indicare il motivo della deroga (almeno 10 caratteri).",
  "er.transition_invalid": "Passaggio di stato non consentito da {from} a {to}.",
  "er.rectify_reason_too_short": "Il motivo della rettifica è troppo breve (minimo {min_length} caratteri).",
  "er.retriage_without_triage": "Non esiste un triage da rivalutare.",
  "er.closure_outcome_invalid": "Esito di chiusura non valido.",
  "er.closure_diagnosis_required": "La diagnosi di chiusura è obbligatoria per questo esito.",
  "er.closure_reason_required": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "er.closure_destination_required": "Indicare la destinazione del paziente.",
  "er.closure_not_found": "Chiusura non trovata.",
  "er.use_closure_endpoint": "Usare la chiusura dell'accesso per questo esito.",
  "er.proposed_department_required": "Indicare il reparto proposto per il ricovero.",
  "er.exam_reason_required": "Il motivo dell'esame è troppo breve (minimo {min_length} caratteri).",
  "er.note_type_invalid": "Tipo di nota non valido.",
  "er.note_body_required": "Il testo della nota è troppo breve.",
  "er.note_not_found": "Nota non trovata.",
  "er.drug_name_required": "Indicare il nome del farmaco.",
  "er.procedure_description_required": "Descrivere la procedura.",
  "er.consultation_specialty_required": "Indicare la specialità della consulenza.",
  "er.consultation_outcome_required": "Indicare l'esito della consulenza.",
  "er.consultation_pending": "La consulenza non è ancora stata conclusa.",
  "er.family_communication_invalid": "Comunicazione ai familiari non valida.",
  "er.room_not_in_er": "La stanza non appartiene al pronto soccorso.",
  "er.obi_room_required": "Indicare la stanza per l'osservazione breve.",
  "er.treatment_record_required": "Registrare il trattamento prima della chiusura.",
  "er.admission_required": "Collegare il ricovero prima di questa operazione.",
  "er.department_missing": "Reparto non configurato.",

  // Ambulatorio
  "opd.clinic_not_found": "Ambulatorio non trovato.",
  "opd.clinic_code_required": "Indicare il codice dell'ambulatorio.",
  "opd.clinic_inactive": "L'ambulatorio è inattivo.",
  "opd.slot_not_found": "Slot non trovato.",
  "opd.slot_taken": "Lo slot è già prenotato.",
  "opd.slot_booked": "Lo slot è già prenotato.",
  "opd.slot_not_free": "Lo slot non è libero.",
  "opd.slot_status_invalid": "Stato dello slot non valido.",
  "opd.slot_minutes_invalid": "Durata dello slot non valida (minimo {min} minuti).",
  "opd.slot_range_invalid": "Intervallo degli slot non valido.",
  "opd.slot_range_too_long": "Intervallo troppo lungo: massimo {max_hours} ore.",
  "opd.reason_required": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "opd.datetime_required": "Indicare data e ora.",
  "opd.datetime_invalid": "Data o ora non valida ({field}).",
  "opd.date_required": "Indicare la data.",
  "opd.date_invalid": "Data non valida.",
  "opd.time_required": "Indicare l'orario.",
  "opd.time_invalid": "Orario non valido.",
  "opd.appointment_not_found": "Appuntamento non trovato.",
  "opd.appointment_closed": "L'appuntamento è chiuso.",
  "opd.appointment_not_movable": "L'appuntamento non è spostabile in questo stato.",
  "opd.visit_not_found": "Visita non trovata.",
  "opd.visit_already_closed": "La visita è già chiusa.",
  "opd.diagnosis_required": "Indicare la diagnosi (minimo {min_length} caratteri).",
  "opd.patient_not_active": "Il paziente non è attivo.",
  "opd.prescription_kind_invalid": "Tipo di prescrizione non valido.",
  "opd.prescription_payload_required": "Indicare il contenuto della prescrizione.",
  "opd.department_not_found": "Reparto non trovato.",

  // Laboratorio
  "lab.request_not_found": "Richiesta non trovata.",
  "lab.request_kind_invalid": "Tipo di richiesta non valido.",
  "lab.priority_invalid": "Priorità non valida.",
  "lab.encounter_required": "Collegare la richiesta a una visita.",
  "lab.encounter_not_found": "Visita non trovata.",
  "lab.test_required": "Selezionare almeno un esame.",
  "lab.test_missing": "Esame non presente nella richiesta.",
  "lab.test_not_found": "Esame non trovato.",
  "lab.test_code_required": "Indicare il codice dell'esame.",
  "lab.result_type_invalid": "Tipo di risultato non valido.",
  "lab.results_required": "Inserire i risultati degli esami.",
  "lab.results_incomplete": "Mancano risultati per alcuni esami della richiesta.",
  "lab.result_already_entered": "Esiste già un risultato per questo esame.",
  "lab.text_value_required": "Indicare il valore testuale per {test_code}.",
  "lab.cancel_reason_required": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "lab.sex_invalid": "Sesso non valido per l'intervallo di riferimento.",
  "lab.range_invalid": "Intervallo di riferimento non valido.",
  "imaging.modality_invalid": "Modalità imaging non valida.",
  "imaging.body_part_required": "Indicare la parte del corpo.",
  "radiology.orthanc_not_configured":
    "Orthanc non è configurato: aggiungere OPENCARE_ORTHANC_URL e la password nel file .env del server e riavviare il servizio OpenCare.",
  "radiology.orthanc_unavailable":
    "Orthanc non risponde (codice {status}): controllare che il servizio orthanc sia attivo sulla VM.",
  "radiology.orthanc_study_not_found": "Studio non trovato su Orthanc.",
  "radiology.orthanc_already_imported": "Questo studio Orthanc è già stato importato in Radiologia.",
  "radiology.orthanc_study_required": "Indicare lo studio Orthanc da importare.",
  "radiology.study_claimed": "L'esame è già in carico a {radiologist}.",
  "radiology.study_claimed_by_other": "L'esame è in carico a un altro radiologo.",
  "radiology.template_name_required": "Indicare un nome per il modello di referto.",
  "radiology.template_not_found": "Modello di referto non trovato.",
  "report.mirrored_source": "Referto copiato da un'altra scheda: si modifica dalla scheda di origine.",

  // Farmacia
  "pharmacy.item_not_found": "Articolo non trovato.",
  "pharmacy.item_fields_required": "Indicare codice e descrizione dell'articolo.",
  "pharmacy.item_kind_invalid": "Tipo di articolo non valido.",
  "pharmacy.lot_not_found": "Lotto non trovato.",
  "pharmacy.lot_number_required": "Indicare il numero di lotto.",
  "pharmacy.lot_required": "Selezionare il lotto.",
  "pharmacy.expiry_required": "Indicare la scadenza del lotto.",
  "pharmacy.quantity_positive": "La quantità deve essere maggiore di zero.",
  "pharmacy.quantity_nonzero": "La quantità non può essere zero.",
  "pharmacy.insufficient_stock": "Giacenza insufficiente per il movimento richiesto.",
  "pharmacy.adjustment_reason_required": "Indicare il motivo della rettifica.",
  "pharmacy.department_required": "Indicare il reparto di destinazione.",
  "pharmacy.patient_required": "Indicare il paziente.",
  "pharmacy.er_access_required": "Indicare l'accesso in pronto soccorso.",
  "pharmacy.threshold_invalid": "Soglia di riordino non valida.",
  "pharmacy.supplier_name_required": "Indicare il nome del fornitore.",

  // Referti e documenti
  "report.not_found": "Referto non trovato.",
  "report.patient_required": "Indicare il paziente.",
  "report.kind_invalid": "Tipo di referto non valido.",
  "report.content_required": "Il contenuto del referto è troppo breve (minimo {min_length} caratteri).",
  "report.version_immutable": "La versione è firmata e non può essere modificata.",
  "report.version_not_editable": "La versione non è modificabile in questo stato.",
  "report.not_validated": "Il referto deve essere validato prima di questa operazione.",
  "report.not_signed": "Il referto deve essere firmato prima di questa operazione.",
  "report.already_signed": "Il referto è già firmato.",
  "report.signed_cannot_be_cancelled": "Un referto firmato non può essere annullato.",
  "report.addendum_not_allowed": "Su questo referto non è possibile aggiungere un addendum.",
  "report.validator_must_differ": "Il validatore deve essere diverso dall'autore.",
  "report.delivery_channel_invalid": "Canale di consegna non valido.",
  "report.template_not_found": "Modello di referto non trovato.",
  "report.template_inactive": "Il modello di referto è inattivo.",
  "document.not_found": "Documento non trovato.",
  "document.patient_required": "Indicare il paziente.",
  "document.template_required": "Selezionare il modello.",
  "document.template_not_found": "Modello non trovato.",
  "document.template_not_published": "Il modello non è pubblicato.",
  "document.template_code_required": "Indicare il codice del modello.",
  "document.template_code_taken": "Esiste già un modello con questo codice.",
  "document.template_body_required": "Il corpo del modello è troppo breve (minimo {min_length} caratteri).",
  "document.template_category_invalid": "Categoria del modello non valida.",
  "document.template_variables_invalid": "Variabili del modello non valide.",
  "document.kind_invalid": "Tipo di documento non valido.",
  "document.reason_required": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "document.not_issued": "Il documento non è ancora stato emesso.",
  "document.already_signed": "Il documento è già firmato.",
  "document.signed_cannot_be_cancelled": "Un documento firmato non può essere annullato.",
  "document.version_not_editable": "La versione non è modificabile in questo stato.",
  "document.signature_method_invalid": "Metodo di firma non valido.",
  "document.capture_not_found": "Acquisizione della firma non trovata.",
  "document.capture_not_png": "L'acquisizione deve essere un'immagine PNG.",
  "document.capture_too_large": "Acquisizione troppo grande (massimo {max_bytes} byte).",

  // Cassa e fatturazione
  "billing.charge_not_found": "Addebito non trovato.",
  "billing.charge_not_open": "L'addebito non è aperto.",
  "billing.charge_not_closed": "L'addebito non è chiuso.",
  "billing.charge_balance_open": "L'addebito ha ancora un saldo aperto.",
  "billing.amount_negative": "L'importo non può essere negativo.",
  "billing.quantity_invalid": "Quantità non valida.",
  "billing.payment_amount_zero": "L'importo del pagamento deve essere diverso da zero.",
  "billing.payment_method_invalid": "Metodo di pagamento non valido.",
  "billing.payment_not_found": "Pagamento non trovato.",
  "billing.refund_method_required": "Indicare il metodo del rimborso.",
  "billing.refund_must_be_negative": "Il rimborso deve avere importo negativo.",
  "billing.cash_session_required": "Aprire una sessione di cassa prima di incassare.",
  "billing.cash_session_not_found": "Sessione di cassa non trovata.",
  "billing.cash_session_closed": "La sessione di cassa è chiusa.",
  "billing.cash_session_already_open": "Esiste già una sessione di cassa aperta.",
  "billing.counted_total_invalid": "Totale contato non valido.",
  "billing.ticket_price_item_required": "Selezionare la voce di listino per il ticket.",
  "billing.price_list_not_found": "Listino non trovato.",
  "billing.price_list_code_required": "Indicare il codice del listino.",
  "billing.price_item_not_found": "Voce di listino non trovata.",
  "billing.price_item_code_required": "Indicare il codice della voce.",
  "billing.price_item_kind_invalid": "Tipo di voce non valido.",
  "billing.invoice_not_found": "Fattura non trovata.",
  "billing.fiscal_data_required": "Indicare i dati fiscali per la fattura.",
  "billing.invoice_amount_invalid": "Importo della fattura non valido.",
  "billing.exemption_code_required": "Indicare il codice esenzione.",
  "billing.exemption_not_found": "Esenzione non trovata.",
  "billing.agreement_code_required": "Indicare il codice convenzione.",
  "billing.agreement_not_found": "Convenzione non trovata.",
  "billing.discount_invalid": "Sconto non valido.",
  "billing.encounter_patient_mismatch": "La visita non appartiene al paziente indicato.",

  // Materno-infantile
  "maternal.pregnancy_not_found": "Gravidanza non trovata.",
  "maternal.pregnancy_not_active": "La gravidanza non è attiva.",
  "maternal.pregnancy_already_open": "Esiste già una gravidanza aperta per la paziente.",
  "maternal.patient_not_active": "La paziente non è attiva.",
  "maternal.lmp_or_edd_required": "Indicare la data dell'ultima mestruazione o il parto previsto.",
  "maternal.risk_level_invalid": "Livello di rischio non valido.",
  "maternal.obstetric_history_invalid": "Storia ostetrica non valida.",
  "maternal.weight_invalid": "Peso non valido.",
  "maternal.pa_invalid": "Pressione arteriosa non valida.",
  "maternal.delivery_mode_invalid": "Modalità del parto non valida.",
  "maternal.delivery_not_found": "Parto non trovato.",
  "maternal.delivery_exists": "Il parto è già stato registrato.",
  "maternal.newborn_sex_invalid": "Sesso del neonato non valido.",
  "maternal.newborn_outcome_invalid": "Esito del neonato non valido.",
  "maternal.apgar_invalid": "Punteggio Apgar non valido.",
  "vaccination.vaccine_code_required": "Indicare il codice del vaccino.",
  "vaccination.vaccine_not_found": "Vaccino non trovato.",
  "vaccination.doses_invalid": "Numero di dosi non valido.",
  "vaccination.date_in_future": "La data di somministrazione non può essere nel futuro.",

  // Altro
  "stats.period_invalid": "Periodo non valido: la data finale precede quella iniziale.",
  "stats.limit_invalid": "Limite non valido.",
  "stats.report_invalid": "Tipo di report non valido.",
  "status.query_too_short": "La ricerca richiede almeno {min_length} caratteri.",
  "status.since_invalid": "Data di partenza non valida.",
  "protocol.reason_required": "Il motivo è troppo breve (minimo {min_length} caratteri).",
  "flow.period_required": "Indicare il periodo di riferimento.",
  "flow.period_invalid": "Periodo non valido.",
  "flow.period_too_long": "Periodo troppo lungo: massimo {max_days} giorni.",
  "flow.type_invalid": "Tipo di flusso non valido.",
  "flow.format_invalid": "Formato di esportazione non valido.",
  "flow.validate_before_close": "Validare il flusso prima di chiuderlo.",
  "notification.kind_invalid": "Tipo di notifica non valido.",
  "notification.recipient_required": "Indicare il destinatario.",
  "notification.status_invalid": "Stato della notifica non valido.",
  "compliance.status_invalid": "Stato della scadenza non valido.",
  "archive.title_required": "Indicare il titolo dell'archiviazione.",
  "archive.category_required": "Indicare la categoria.",
  "admin.username_invalid": "Nome utente non valido.",
  "admin.username_taken": "Nome utente già in uso.",
  "admin.role_unknown": "Ruoli sconosciuti: {codes}.",
  "admin.role_duplicate": "Ruolo già assegnato.",
  "admin.department_unknown": "Reparti sconosciuti: {ids}.",
  "admin.permissions_unknown": "Permessi sconosciuti: {missing}.",
  "admin.field_not_editable": "Campi non modificabili: {fields}.",
  "admin.nothing_to_update": "Nessuna modifica da salvare.",
  "admin.last_admin": "Non è possibile rimuovere l'ultimo amministratore.",
  "admin.structure_code_invalid": "Codice struttura non valido: usare lettere, numeri, trattino o underscore (2-16 caratteri).",
  "admin.structure_code_taken": "Esiste già una struttura con questo codice.",
  "admin.structures.forbidden": "Solo la struttura Admin Setup può creare altre strutture.",
  "admin.organization_missing": "Struttura non configurata.",
  "admin.role_missing": "Ruolo amministratore non configurato.",
  "admin.bed_occupied": "Il letto è occupato: non può essere eliminato.",
  "admin.bed_exists": "Esiste già un letto con questo codice.",
  "admin.department_exists": "Esiste già un reparto con questo codice.",
  "admin.room_exists": "Esiste già una stanza con questo codice.",
  "admin.backup_only_sqlite": "I backup sono disponibili solo con database SQLite.",
  "security.invalid_patient_id": "Identificativo paziente non valido.",
  "pagination.invalid_cursor": "Elenco non valido: ricaricare la pagina.",
  "encounter.not_found": "Visita non trovata.",
  "department.not_found": "Reparto non trovato.",
};

const STATUS_MESSAGES = {
  400: "Dati non validi: controllare i campi inseriti.",
  401: "Sessione non valida: effettuare di nuovo l'accesso.",
  403: "Permesso mancante per questa operazione.",
  404: "Risorsa non trovata.",
  409: "Operazione in conflitto con lo stato attuale dei dati.",
  412: "I dati sono cambiati nel frattempo: ricaricare e riprovare.",
  422: "Richiesta rifiutata dal server: controllare i dati inseriti.",
  500: "Errore interno del server.",
};

function fill(template, params) {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (match, key) => {
    const value = params[key];
    if (value === undefined || value === null || value === "") return "—";
    if (Array.isArray(value)) return value.map((item) => String(item)).join(", ");
    return String(value);
  });
}

// Traduzioni delle frasi standard di Pydantic sui campi del corpo richiesta.
const VALIDATION_HINTS = [
  [/field required/i, "campo obbligatorio"],
  [/string should have at least/i, "testo troppo corto"],
  [/string should have at most/i, "testo troppo lungo"],
  [/valid date/i, "data non valida"],
  [/valid datetime/i, "data e ora non valide"],
  [/valid integer/i, "numero intero non valido"],
  [/valid number/i, "numero non valido"],
  [/valid boolean/i, "valore sì/no non valido"],
  [/extra fields not permitted/i, "campo non previsto"],
  [/value is not a valid/i, "valore non valido"],
];

function describeValidation(item) {
  const field = (item.loc ?? []).filter((part) => part !== "body").join(".");
  const hint =
    VALIDATION_HINTS.find(([pattern]) => pattern.test(item.msg))?.[1] ?? item.msg;
  return field ? `campo ${field}: ${hint}` : hint;
}

export function describeError(error) {
  if (error instanceof ApiError) {
    const known = MESSAGES[error.code];
    if (known) return fill(known, error.params);
    if (error.validation.length) {
      const parts = error.validation.slice(0, 3).map(describeValidation).join("; ");
      return `Dati non validi — ${parts}.`;
    }
    if (error.code.startsWith("http.") && STATUS_MESSAGES[error.status]) {
      return STATUS_MESSAGES[error.status];
    }
    return `Operazione rifiutata dal server (${error.code}).`;
  }
  if (error instanceof TypeError) {
    return "Impossibile contattare il server: verificare che il backend sia avviato.";
  }
  return error?.message ?? "Errore imprevisto.";
}

function readCookie(name) {
  const prefix = `${name}=`;
  const match = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(prefix));
  return match ? decodeURIComponent(match.slice(prefix.length)) : null;
}

export function setSession(tokens) {
  if (!tokens) return;
  accessToken = tokens.access_token ?? accessToken;
  csrfToken = tokens.csrf_token ?? csrfToken;
}

export function clearSession() {
  accessToken = null;
  csrfToken = null;
}

export function onSessionExpired(handler) {
  expiredHandler = handler ?? (() => {});
}

async function toApiError(response) {
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  return new ApiError(response.status, payload);
}

async function rawRequest(path, { method, body, authenticated, headers: extraHeaders }) {
  const headers = { Accept: "application/json", ...extraHeaders };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (authenticated && accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  const csrf = csrfToken ?? readCookie(CSRF_COOKIE);
  if (csrf) headers["X-CSRF-Token"] = csrf;

  return fetch(`${API_BASE}${path}`, {
    method,
    headers,
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

async function parseBody(response) {
  if (response.status === 204) return null;
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) return response.text();
  return response.json();
}

export async function request(
  path,
  { method = "GET", body, authenticated = true, retry = true } = {},
) {
  const response = await rawRequest(path, { method, body, authenticated });

  if (response.status === 401 && authenticated && retry) {
    const restored = await refreshSession();
    if (restored) {
      return request(path, { method, body, authenticated, retry: false });
    }
    expiredHandler();
  }
  if (!response.ok) throw await toApiError(response);
  return parseBody(response);
}

/**
 * Rinnova la sessione usando il cookie di refresh. Le chiamate concorrenti
 * condividono la stessa promessa: il backend ruota il token e considererebbe
 * un secondo uso dello stesso token come riutilizzo (sessione revocata).
 */
export function refreshSession() {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      const response = await rawRequest("/auth/refresh", {
        method: "POST",
        authenticated: false,
      });
      if (!response.ok) {
        clearSession();
        return null;
      }
      const tokens = await response.json();
      setSession(tokens);
      return tokens;
    } catch {
      clearSession();
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

export async function login(structureCode, username, password) {
  const tokens = await request("/auth/login", {
    method: "POST",
    body: {
      structure_code: structureCode,
      username,
      password,
    },
    authenticated: false,
  });
  setSession(tokens);
  return tokens;
}

export async function logout() {
  try {
    await request("/auth/logout", { method: "POST" });
  } finally {
    clearSession();
  }
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  put: (path, body) => request(path, { method: "PUT", body }),
  del: (path) => request(path, { method: "DELETE" }),
};

/**
 * Esegue una qualsiasi operazione del catalogo API restituendo status e corpo.
 * Se la risposta non e JSON (PDF, CSV) restituisce il blob da scaricare.
 */
export async function executeOperation({
  method = "GET",
  path,
  body,
  headers = {},
  retry = true,
}) {
  const response = await rawRequest(path, {
    method,
    body,
    authenticated: true,
    headers,
  });

  if (response.status === 401 && retry) {
    const restored = await refreshSession();
    if (restored) {
      return executeOperation({ method, path, body, headers, retry: false });
    }
    expiredHandler();
  }
  if (!response.ok) throw await toApiError(response);

  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    const data = response.status === 204 ? null : await response.json();
    return { status: response.status, contentType, data };
  }

  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
  return {
    status: response.status,
    contentType,
    blob,
    filename: match ? decodeURIComponent(match[1]) : null,
  };
}
