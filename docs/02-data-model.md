# OpenCare — Modello dati e diagrammi ER (Fase 0)

> Riferimento per le migrazioni Alembic di tutte le fasi. Codice e schema in inglese, UI in italiano.

## 1. Convenzioni

| Aspetto | Regola |
|---------|--------|
| Nomi tabelle | plurale `snake_case` in inglese (`patients`, `er_accesses`, `report_versions`) |
| Chiavi primarie | `id TEXT(26)` — **ULID** generato applicativamente (`core/ids.py`), ordinabile per tempo |
| Chiavi esterne | `<entità>_id`, `ON DELETE RESTRICT` di default; `CASCADE` solo per tabelle figlie puramente tecniche (es. `archive_item_tags`) |
| Timestamp | `TIMESTAMP` UTC (`created_at`, `updated_at`), nelle API ISO 8601 con `Z` |
| Autore | ogni tabella clinica ha `created_by` (FK `users`) obbligatorio |
| Cancellazione | nessuna `DELETE` logica: campi `voided_at`, `voided_by`, `void_reason` oppure `status` |
| Campi cifrati (T1/T3) | colonna `*_enc` gestita dal TypeDecorator `EncryptedString` (AES-256-GCM) |
| Blind index | colonna `<campo>_bidx TEXT(64)` = HMAC-SHA256 del valore normalizzato |
| Enum | `TEXT` + `CHECK (col IN (...))`; l'enum Python vive in `domain/enums.py` (fonte unica) |
| Denormalizzazioni | solo se necessarie al tabellone (`er_accesses.state`, `patient_status.*`), con trigger/evento che le mantiene |

## 2. Mappa dei domini

```mermaid
flowchart TB
    CFG["Configurazione<br/>organization, department, room, bed,<br/>user, role, permission, audit_log"]
    PAT["Paziente<br/>patients, identifiers, alerts,<br/>consents, status, merges"]
    ENC["Incontri<br/>encounters, admissions, transfers,<br/>diagnoses, notes, observations"]
    ER["Pronto Soccorso<br/>er_accesses, triage, transitions,<br/>notes, medications, closures"]
    DOC["Documenti e referti<br/>reports, versions, signatures,<br/>documents, templates, artifacts"]
    BUR["Burocrazia<br/>protocol, flows, notifications,<br/>archive, retention, exemptions"]
    OPD["Ambulatorio e laboratorio<br/>clinics, appointments, requests,<br/>results, imaging"]
    PHA["Farmacia<br/>items, lots, movements, kits"]
    MAT["Materno-infantile<br/>pregnancies, deliveries, vaccinations"]
    BIL["Fatturazione<br/>charges, payments, invoices, cash"]

    CFG --> PAT
    PAT --> ENC
    PAT --> ER
    ENC --> ER
    ENC --> DOC
    ER --> DOC
    DOC --> BUR
    ER --> BUR
    ENC --> OPD
    ENC --> BIL
    PAT --> MAT
    PHA --> ER
    PHA --> ENC
```

`encounters` è il perno: `er_accesses`, `admissions`, `opd_visits` sono estensioni 1:1 tipizzate
(vincolo `UNIQUE(encounter_id)` su ciascuna).

---

## 3. Dominio: configurazione, utenti, sicurezza

```mermaid
erDiagram
    ORGANIZATION ||--o{ DEPARTMENT : "articola"
    ORGANIZATION ||--o{ USER : "impiega"
    ORGANIZATION ||--o{ CONFIG_PARAMETER : "configura"
    DEPARTMENT ||--o{ ROOM : "contiene"
    ROOM ||--o{ BED : "contiene"
    USER }o--o{ ROLE : "user_roles"
    ROLE }o--o{ PERMISSION : "role_permissions"
    USER ||--o{ USER_SESSION : "apre"
    USER ||--o{ BREAK_GLASS_GRANT : "richiede"
    PATIENT ||--o{ BREAK_GLASS_GRANT : "riguarda"

    ORGANIZATION {
        text id PK
        text name
        text legal_name
        text tax_code
        text address
        text phone
        text logo_path
        text timezone
        text default_locale
    }
    DEPARTMENT {
        text id PK
        text organization_id FK
        text code
        text name
        text kind
        bool is_er
        bool is_operating_theatre
        int beds_count
        bool active
    }
    ROOM {
        text id PK
        text department_id FK
        text code
        text name
        text kind
        int capacity
        bool active
    }
    BED {
        text id PK
        text room_id FK
        text code
        text status
        bool isolation_capable
    }
    USER {
        text id PK
        text organization_id FK
        text username
        text full_name
        text email_enc
        text phone_enc
        text password_hash
        text professional_role
        text license_number_enc
        bool active
        bool must_change_password
        timestamp last_login_at
        int failed_attempts
        timestamp locked_until
    }
    ROLE {
        text id PK
        text code
        text name_key
        bool is_system
        text description_key
    }
    PERMISSION {
        text id PK
        text code
        text description_key
        text module
    }
    USER_SESSION {
        text id PK
        text user_id FK
        text refresh_token_hash
        text family_id
        timestamp issued_at
        timestamp expires_at
        timestamp revoked_at
        text ip
        text user_agent
    }
    BREAK_GLASS_GRANT {
        text id PK
        text user_id FK
        text patient_id FK
        text reason
        timestamp granted_at
        timestamp expires_at
        timestamp revoked_at
        text ip
    }
    CONFIG_PARAMETER {
        text id PK
        text organization_id FK
        text key
        text value_json
        text value_type
        text description_key
    }
    AUDIT_LOG {
        text id PK
        timestamp occurred_at
        text actor_id FK
        text actor_role
        text action
        text entity
        text entity_id
        text patient_id
        text request_id
        text ip
        text reason
        text break_glass_grant_id FK
        text prev_hash
        text hash
    }
```

**Note di progetto**

- `permissions.code` è la stringa `dominio.risorsa.azione` (es. `er.triage.create`). I ruoli di
  sistema sono: `admin`, `medical_director`, `er_doctor`, `er_triage_nurse`, `ward_doctor`,
  `ward_nurse`, `outpatient_doctor`, `lab_technician`, `pharmacist`, `admin_staff`, `cashier`,
  `midwife`, `readonly_auditor`.
- `rooms.kind`: `WARD`, `ER`, `OBSERVATION`, `OPD`, `OR`, `IMAGING`, `LAB`. Sale PS e postazioni
  ambulatorio sono `rooms`; i posti letto/OBI sono `beds`.
- `audit_log` è append-only (trigger) ed è la sola tabella senza `updated_at`.

---

## 4. Dominio: paziente

```mermaid
erDiagram
    PATIENT ||--o{ PATIENT_IDENTIFIER : "possiede"
    PATIENT ||--o{ PATIENT_ALERT : "ha"
    PATIENT ||--o{ PATIENT_CONSENT : "esprime"
    PATIENT ||--o{ PATIENT_STATUS_HISTORY : "attraversa"
    PATIENT ||--|| PATIENT_STATUS : "stato_corrente"
    PATIENT ||--o{ NEXT_OF_KIN : "contatta"
    PATIENT ||--o{ PATIENT_MERGE : "fuso_in"
    PATIENT ||--o{ ENCOUNTER : "sostiene"
    PATIENT ||--o{ PATIENT_EXEMPTION : "usufruisce"

    PATIENT {
        text id PK
        text chart_number
        text last_name
        text first_name
        text search_normalized
        date birth_date
        text birth_place
        text sex
        text blood_group
        text nationality
        text status
        bool identity_confirmed
        bool is_provisional
        text provisional_code
        text fiscal_code_enc
        text fiscal_code_bidx
        text health_card_enc
        text health_card_bidx
        text stp_code_enc
        text stp_code_bidx
        text eni_code_enc
        text phone_enc
        text email_enc
        text address_enc
        text allergies_enc
        text clinical_notes_enc
        text merged_into_id FK
        timestamp anonymized_at
        text created_by
    }
    PATIENT_IDENTIFIER {
        text id PK
        text patient_id FK
        text kind
        text value_enc
        text value_bidx
        date valid_from
        date valid_to
        text issuer
    }
    PATIENT_ALERT {
        text id PK
        text patient_id FK
        text kind
        text severity
        text description_enc
        timestamp active_from
        timestamp active_to
        text created_by
    }
    PATIENT_CONSENT {
        text id PK
        text patient_id FK
        text kind
        text granted
        text version
        text template_id FK
        timestamp granted_at
        timestamp revoked_at
        text document_id FK
    }
    PATIENT_STATUS {
        text id PK
        text patient_id FK
        text location_type
        text encounter_id FK
        text er_access_id FK
        text department_id FK
        text room_id FK
        text bed_id FK
        text clinical_condition
        timestamp updated_at
        text updated_by
    }
    PATIENT_STATUS_HISTORY {
        text id PK
        text patient_id FK
        text location_type
        text encounter_id FK
        text department_id FK
        text bed_id FK
        text clinical_condition
        text source_event
        timestamp from_at
        timestamp to_at
        text actor_id
    }
    NEXT_OF_KIN {
        text id PK
        text patient_id FK
        text full_name
        text relationship
        text phone_enc
        text is_legal_guardian
    }
    PATIENT_MERGE {
        text id PK
        text source_patient_id FK
        text target_patient_id FK
        text match_score
        text reason
        text executed_by
        timestamp executed_at
        text undone_at
    }
    PATIENT_EXEMPTION {
        text id PK
        text patient_id FK
        text exemption_code_id FK
        date valid_from
        date valid_to
        text document_id FK
    }
```

**Regole**

- `patients.status`: `ACTIVE`, `MERGED`, `ANONYMIZED`, `DECEASED`.
- Paziente non identificato: `is_provisional = true`, `provisional_code` tipo `SCON-2026-000123`,
  `last_name = 'SCONOSCIUTO'`, `identity_confirmed = false`. La fusione produce un record
  `patient_merges`, sposta gli `encounters` sul target, marca il sorgente `MERGED` con
  `merged_into_id` (nessuna cancellazione, timeline preservata) ed è reversibile entro N giorni
  (`patient_merges.undone_at`) — reversibilità tecnica, sempre tracciata.
- `search_normalized` = `normalize(last_name + ' ' + first_name + ' ' + aliases)` (minuscolo, senza
  diacritici, spazi singoli). Indice B-tree; usato per prefisso.
- `patient_identifiers.kind`: `FISCAL_CODE`, `HEALTH_CARD`, `STP`, `ENI`, `PASSPORT`, `OTHER`.
- Alert `kind`: `ALLERGY`, `INFECTION_ISOLATION`, `FALL_RISK`, `DNR`, `IDENTITY_UNCONFIRMED`,
  `PREGNANCY`, `ANTICOAGULATION`. Alimentano il banner globale (§9 architecture).

---

## 5. Dominio: incontri, ricoveri, cartella clinica

```mermaid
erDiagram
    ENCOUNTER ||--o| ER_ACCESS : "tipo_ER"
    ENCOUNTER ||--o| ADMISSION : "tipo_INPATIENT"
    ENCOUNTER ||--o| OPD_VISIT : "tipo_OUTPATIENT"
    ADMISSION ||--o{ BED_ASSIGNMENT : "occupa"
    ADMISSION ||--o{ TRANSFER : "trasferisce"
    ADMISSION ||--o{ DIAGNOSIS : "diagnosi"
    ADMISSION ||--o{ INTERVENTION : "interventi"
    ENCOUNTER ||--o{ CLINICAL_NOTE : "diario"
    ENCOUNTER ||--o{ OBSERVATION : "parametri"
    ENCOUNTER ||--o{ NURSING_HANDOVER : "consegne"
    ENCOUNTER ||--o{ SERVICE_REQUEST : "richieste"
    ENCOUNTER ||--o{ REPORT : "referti"
    ENCOUNTER ||--o{ CHARGE : "conto"

    ENCOUNTER {
        text id PK
        text patient_id FK
        text type
        text status
        text department_id FK
        text primary_clinician_id FK
        timestamp started_at
        timestamp ended_at
        text created_by
    }
    ADMISSION {
        text id PK
        text encounter_id FK
        text admission_type
        text admission_source
        text er_access_id FK
        text admitting_diagnosis_enc
        text icd10_admitting_enc
        text responsible_doctor_id FK
        timestamp admitted_at
        timestamp discharged_at
        text discharge_type_id FK
        text discharge_outcome
        text discharge_diagnosis_enc
        text icd10_discharge_enc
        int los_days
        text sdo_status
    }
    BED_ASSIGNMENT {
        text id PK
        text admission_id FK
        text bed_id FK
        timestamp from_at
        timestamp to_at
        text assigned_by
    }
    TRANSFER {
        text id PK
        text admission_id FK
        text from_department_id FK
        text to_department_id FK
        text from_bed_id FK
        text to_bed_id FK
        timestamp occurred_at
        text reason
        text approved_by
    }
    DIAGNOSIS {
        text id PK
        text encounter_id FK
        text coding_system
        text code
        text description_enc
        text kind
        timestamp diagnosed_at
        text clinician_id FK
    }
    INTERVENTION {
        text id PK
        text admission_id FK
        text code
        text name_enc
        timestamp started_at
        timestamp ended_at
        text surgeon_id FK
        text theatre_room_id FK
        text outcome
        text notes_enc
    }
    CLINICAL_NOTE {
        text id PK
        text encounter_id FK
        text note_type
        text body_enc
        text corrects_note_id FK
        timestamp recorded_at
        text author_id FK
        text author_role
    }
    OBSERVATION {
        text id PK
        text encounter_id FK
        text context
        text kind
        text values_json_enc
        timestamp measured_at
        text recorded_by
        text news2_score
        bool is_abnormal
    }
    NURSING_HANDOVER {
        text id PK
        text encounter_id FK
        text shift
        text body_enc
        text needs_enc
        timestamp recorded_at
        text author_id FK
        text received_by FK
    }
```

**Regole**

- `encounters.status`: `OPEN`, `CLOSED`, `CANCELLED`.
- `admissions.admission_type`: `ORDINARY`, `DAY_HOSPITAL`, `URGENCY`, `FROM_ER`, `TRANSFER_IN`.
- `admissions.discharge_outcome`: `HOME`, `TRANSFER`, `DECEASED`, `VOLUNTARY`, `AGAINST_ADVICE`.
- Giorni di degenza: calcolati (non inseriti) come differenza di date di calendario, salvati in
  `los_days` alla dimissione per le statistiche e comunque ricalcolabili.
- `clinical_notes` append-only (trigger); rettifica tramite `corrects_note_id`.
- `observations.kind`: `VITAL_SIGNS`, `PAIN`, `GCS`, `NEWS2`, `GLUCOSE`, `WEIGHT`, `HEIGHT`,
  `URINE_OUTPUT`. `values_json_enc` contiene i campi strutturati (PA sistolica/diastolica, FC, FR,
  SpO2, temperatura, glicemia, dolore NRS, GCS componenti).

---

## 6. Dominio: Pronto Soccorso

```mermaid
erDiagram
    ER_ACCESS ||--o{ ER_TRIAGE : "valutazioni"
    ER_ACCESS ||--o{ ER_STATE_TRANSITION : "storia_stati"
    ER_ACCESS ||--o{ ER_NOTE : "diario"
    ER_ACCESS ||--o{ ER_MEDICATION_ADMIN : "terapie"
    ER_ACCESS ||--o{ ER_PROCEDURE : "procedure"
    ER_ACCESS ||--o{ ER_CONSULTATION : "consulenze"
    ER_ACCESS ||--o{ ER_FAMILY_COMMUNICATION : "comunicazioni"
    ER_ACCESS ||--o{ ER_ASSIGNMENT : "postazione"
    ER_ACCESS ||--|| ER_CLOSURE : "chiusura"
    ER_TRIAGE }o--|| TRIAGE_CODE : "codice"
    ER_ACCESS }o--|| PATIENT : "paziente"

    ER_ACCESS {
        text id PK
        text encounter_id FK
        text patient_id FK
        text access_number
        text arrival_mode
        text chief_complaint_enc
        text referral_source
        text state
        bool is_anonymous
        text provisional_patient_code
        text current_triage_code
        text current_room_id FK
        text current_clinician_id FK
        timestamp registered_at
        timestamp triaged_at
        timestamp visit_started_at
        timestamp closed_at
        int wait_target_minutes
        bool overdue
        text source
        timestamp client_created_at
        timestamp synced_at
        text created_by
        int state_version
    }
    ER_TRIAGE {
        text id PK
        text er_access_id FK
        int sequence
        text code_assigned
        text code_suggested
        text override_reason
        text chief_complaint_enc
        int pa_systolic
        int pa_diastolic
        int heart_rate
        int respiratory_rate
        int spo2
        numeric temperature
        int glucose
        int pain_nrs
        int gcs_total
        int news2
        text pathways
        bool pregnant
        bool trauma
        text allergies_snapshot_enc
        text nurse_notes_enc
        timestamp assessed_at
        text nurse_id FK
        text fast_track_id FK
    }
    ER_STATE_TRANSITION {
        text id PK
        text er_access_id FK
        text from_state
        text to_state
        text reason
        text actor_id FK
        text actor_role
        timestamp occurred_at
        int duration_seconds
        bool forced
    }
    ER_NOTE {
        text id PK
        text er_access_id FK
        text note_type
        text body_enc
        text corrects_note_id FK
        timestamp recorded_at
        text author_id FK
        text author_role
    }
    ER_MEDICATION_ADMIN {
        text id PK
        text er_access_id FK
        text pharmacy_item_id FK
        text lot_id FK
        text drug_name_enc
        text dose
        text route
        timestamp administered_at
        text administered_by FK
        text notes_enc
    }
    ER_PROCEDURE {
        text id PK
        text er_access_id FK
        text code
        text description_enc
        timestamp performed_at
        text performed_by FK
        text notes_enc
    }
    ER_CONSULTATION {
        text id PK
        text er_access_id FK
        text specialty
        text requested_by FK
        timestamp requested_at
        text consultant_id FK
        timestamp answered_at
        text outcome_enc
    }
    ER_FAMILY_COMMUNICATION {
        text id PK
        text er_access_id FK
        text recipient_name
        text relationship
        text content_enc
        timestamp occurred_at
        text author_id FK
    }
    ER_ASSIGNMENT {
        text id PK
        text er_access_id FK
        text room_id FK
        text clinician_id FK
        timestamp from_at
        timestamp to_at
        text assigned_by
    }
    ER_CLOSURE {
        text id PK
        text er_access_id FK
        text outcome
        text anamnesis_enc
        text objective_exam_enc
        text diagnosis_enc
        text icd10_code
        text therapy_enc
        text prognosis_enc
        text discharge_instructions_enc
        text follow_up_enc
        text discharge_type_id FK
        timestamp closed_at
        text doctor_id FK
        text report_id FK
        bool ticket_due
        text notes_enc
    }
    TRIAGE_CODE {
        text id PK
        text code
        text label_key
        text color_hex
        text icon
        int target_minutes
        int reassessment_minutes
        int priority
        bool active
    }
```

**Regole**

- `er_accesses.state` è la **proiezione corrente** calcolata dalle transizioni (trigger applicativo +
  test di coerenza); `er_state_transitions` è la verità storica.
- `access_number` progressivo per anno: `PS-2026-000123`, generato da `protocol_sequences`.
- `current_triage_code` denormalizzato per il tabellone; aggiornato solo da `er_triage` service.
- `er_triages` immutabile: un nuovo triage/retriage è una nuova riga con `sequence + 1`; il campo
  `code_suggested` conserva il suggerimento del motore a regole e `override_reason` è obbligatorio
  se `code_assigned <> code_suggested` (vincolo applicativo + CHECK sulla lunghezza).
- `er_accesses.source`: `ONLINE` | `OFFLINE` (sincronizzato da modalità emergenza).
- `wait_target_minutes` fotografa il target del codice al momento del triage (i target possono
  cambiare in configurazione, la storia no).
- `er_notes` e `er_medication_admins` append-only; nessun `UPDATE`/`DELETE` (trigger).
- Il verbale di PS è un `clinical_documents` + `reports` generato da `er_closures` (Fase 7), non un
  blob modificabile dentro `er_accesses`.

---

## 7. Dominio: refertazione e documenti

```mermaid
erDiagram
    REPORT ||--o{ REPORT_VERSION : "versioni"
    REPORT_VERSION ||--o{ REPORT_SIGNATURE : "firme"
    REPORT_VERSION ||--o{ REPORT_ATTACHMENT : "allegati"
    REPORT ||--o{ REPORT_DELIVERY : "consegne"
    REPORT_TEMPLATE ||--o{ REPORT : "modello"
    CLINICAL_DOCUMENT ||--o{ DOCUMENT_VERSION : "versioni"
    DOCUMENT_VERSION ||--o{ DOCUMENT_SIGNATURE : "firme"
    DOCUMENT_TEMPLATE ||--o{ DOCUMENT_TEMPLATE_VERSION : "versioni"
    DOCUMENT_VERSION ||--o{ DOCUMENT_ARTIFACT : "pdf_e_hash"

    REPORT {
        text id PK
        text encounter_id FK
        text patient_id FK
        text kind
        text template_id FK
        text status
        text current_version_id FK
        timestamp created_at
        text created_by
    }
    REPORT_VERSION {
        text id PK
        text report_id FK
        int version_no
        text status
        text content_json_enc
        text plain_text_enc
        text body_hash
        text diagnosis_enc
        text icd10_code
        text addendum_of_version_id FK
        text rectification_reason_enc
        timestamp created_at
        text author_id FK
    }
    REPORT_SIGNATURE {
        text id PK
        text report_version_id FK
        text signature_method
        text signer_id FK
        text signer_role
        text document_hash
        text hash_algorithm
        text plugin_payload_json
        timestamp signed_at
        text ip
    }
    REPORT_ATTACHMENT {
        text id PK
        text report_version_id FK
        text filename
        text mime_type
        int size_bytes
        text storage_path
        text sha256
        timestamp attached_at
        text attached_by
    }
    REPORT_DELIVERY {
        text id PK
        text report_id FK
        text report_version_id FK
        text channel
        text recipient_enc
        timestamp delivered_at
        text delivered_by
        text acknowledgement
    }
    REPORT_TEMPLATE {
        text id PK
        text code
        text name_key
        text specialty
        text kind
        text schema_json
        bool active
    }
    CLINICAL_DOCUMENT {
        text id PK
        text patient_id FK
        text encounter_id FK
        text er_access_id FK
        text kind
        text status
        text template_version_id FK
        text protocol_entry_id FK
        text current_version_id FK
        timestamp created_at
        text created_by
    }
    DOCUMENT_VERSION {
        text id PK
        text document_id FK
        int version_no
        text rendered_html_enc
        text data_json_enc
        text body_hash
        text status
        timestamp created_at
        text author_id FK
    }
    DOCUMENT_SIGNATURE {
        text id PK
        text document_version_id FK
        text signature_method
        text signer_id FK
        text document_hash
        timestamp signed_at
        text capture_id FK
    }
    DOCUMENT_TEMPLATE {
        text id PK
        text code
        text name_key
        text category
        text language
        bool active
        text current_version_id FK
    }
    DOCUMENT_TEMPLATE_VERSION {
        text id PK
        text template_id FK
        int version_no
        text body_jinja
        text variables_schema_json
        text header_html
        text footer_html
        text logo_path
        timestamp created_at
        text created_by
        bool published
    }
    DOCUMENT_ARTIFACT {
        text id PK
        text document_version_id FK
        text report_version_id FK
        text kind
        text storage_path
        text sha256
        int size_bytes
        timestamp generated_at
        text renderer
    }
    SIGNATURE_CAPTURE {
        text id PK
        text patient_id FK
        text image_path
        text sha256
        text device_info
        timestamp captured_at
        text captured_by
    }
```

**Regole**

- `reports.status`: `DRAFT`, `IN_VALIDATION`, `VALIDATED`, `SIGNED`, `RECTIFIED`, `CANCELLED`.
  `report_versions.status` segue lo stesso ciclo; una versione firmata non cambia più.
- `report_versions.body_hash` = SHA-256 del payload canonico (`json.dumps` ordinato, UTF-8), usato
  da `GET /reports/{id}/versions/{v}/verify`.
- Addendum: nuova `report_version` con `addendum_of_version_id`; lo stato del report passa a
  `RECTIFIED`; la versione precedente resta consultabile e firmata.
- `document_templates` versionati: modificare un modello pubblicato crea una nuova versione; i
  documenti emessi restano legati alla versione usata (`template_version_id`).
- `report_deliveries` è il registro consegne (chi, quando, canale, destinatario cifrato).

---

## 8. Dominio: burocrazia, protocollo, archivio

```mermaid
erDiagram
    PROTOCOL_SEQUENCE ||--o{ PROTOCOL_ENTRY : "emette"
    CLINICAL_DOCUMENT ||--o| PROTOCOL_ENTRY : "protocollato"
    FLOW_EXPORT ||--o{ FLOW_EXPORT_ITEM : "contiene"
    FLOW_EXPORT ||--o{ FLOW_ISSUE : "segnala"
    ADMISSION ||--o{ FLOW_EXPORT_ITEM : "SDO"
    PATIENT ||--o{ MANDATORY_NOTIFICATION : "riguarda"
    ARCHIVE_ITEM ||--o{ ARCHIVE_ITEM_TAG : "taggato"
    ARCHIVE_TAG ||--o{ ARCHIVE_ITEM_TAG : "classifica"
    RETENTION_RULE ||--o{ ARCHIVE_ITEM : "regola"
    PATIENT ||--o{ ARCHIVE_ITEM : "possiede"

    PROTOCOL_SEQUENCE {
        text id PK
        text scope
        int year
        int next_value
        text prefix
    }
    PROTOCOL_ENTRY {
        text id PK
        text sequence_id FK
        int number
        text formatted_number
        text document_kind
        text document_id FK
        timestamp registered_at
        text registered_by
    }
    FLOW_EXPORT {
        text id PK
        text flow_type
        date period_start
        date period_end
        text status
        text format
        text file_path
        text sha256
        int records_count
        int errors_count
        timestamp created_at
        text created_by
    }
    FLOW_EXPORT_ITEM {
        text id PK
        text export_id FK
        text record_type
        text record_id FK
        text payload_json
        bool valid
    }
    FLOW_ISSUE {
        text id PK
        text export_id FK
        text record_id FK
        text severity
        text field
        text code
        text detail
    }
    MANDATORY_NOTIFICATION {
        text id PK
        text patient_id FK
        text kind
        text disease_code
        timestamp notified_at
        text recipient
        text document_id FK
        text status
        timestamp deadline_at
    }
    COMPLIANCE_DEADLINE {
        text id PK
        text kind
        text reference_id
        timestamp due_at
        text status
        text owner_id FK
        timestamp completed_at
    }
    ARCHIVE_ITEM {
        text id PK
        text patient_id FK
        text document_id FK
        text title
        text category
        text storage_path
        text sha256
        timestamp created_at
        timestamp retain_until
        text retention_rule_id FK
        text status
    }
    ARCHIVE_TAG {
        text id PK
        text code
        text label_key
    }
    ARCHIVE_ITEM_TAG {
        text archive_item_id FK
        text tag_id FK
    }
    RETENTION_RULE {
        text id PK
        text category
        int retention_years
        text disposal_action
        bool requires_approval
        bool active
    }
    EXEMPTION_CODE {
        text id PK
        text code
        text description_key
        bool ticket_exempt
        date valid_from
        date valid_to
    }
```

**Regole**

- Numerazione: `UPDATE protocol_sequences SET next_value = next_value + 1 WHERE scope=? AND year=?`
  in `BEGIN IMMEDIATE`, poi `INSERT` dell'entry con `number`, `formatted_number`
  (`<prefix>-<year>-<numero a 6 cifre>`). Nessun buco in caso di rollback; concorrenza serializzata
  da SQLite. Ambito separato per PS (`PS`), SDO (`SDO`), certificati (`CERT`), verbali (`VERB`),
  documenti generici (`DOC`).
- `flow_exports.flow_type`: `SDO`, `ER_ACCESSI`, `VACCINAZIONI`, `MORBILITA`. Formato `CSV` o `XML`.
  Controlli di completezza producono `flow_issues` **bloccanti** (`ERROR`) o `WARNING`.
- `archive_items.status`: `ACTIVE`, `ARCHIVED`, `PENDING_DISPOSAL`, `DISPOSED`. Lo scarto richiede
  un'esecuzione tracciata e, se `requires_approval`, doppia firma.

---

## 9. Dominio: ambulatorio e laboratorio

```mermaid
erDiagram
    CLINIC ||--o{ APPOINTMENT_SLOT : "genera"
    APPOINTMENT_SLOT ||--o| APPOINTMENT : "prenotato"
    APPOINTMENT ||--o| OPD_VISIT : "diventa"
    CLINIC ||--o{ QUEUE_TICKET : "coda"
    OPD_VISIT ||--o{ PRESCRIPTION : "prescrive"
    ENCOUNTER ||--o{ SERVICE_REQUEST : "richiede"
    SERVICE_REQUEST ||--o{ SERVICE_REQUEST_ITEM : "voci"
    SERVICE_REQUEST_ITEM ||--o| LAB_RESULT : "esito"
    LAB_TEST ||--o{ LAB_REFERENCE_RANGE : "intervalli"
    LAB_TEST ||--o{ SERVICE_REQUEST_ITEM : "richiesto"
    ENCOUNTER ||--o{ IMAGING_STUDY : "imaging"

    CLINIC {
        text id PK
        text department_id FK
        text code
        text name_key
        text specialty
        int slot_minutes
        bool active
    }
    APPOINTMENT_SLOT {
        text id PK
        text clinic_id FK
        text clinician_id FK
        timestamp starts_at
        timestamp ends_at
        text status
    }
    APPOINTMENT {
        text id PK
        text slot_id FK
        text patient_id FK
        text clinic_id FK
        text clinician_id FK
        text reason_enc
        text status
        text booker_id FK
        bool from_er
        text encounter_id FK
    }
    OPD_VISIT {
        text id PK
        text encounter_id FK
        text appointment_id FK
        text clinic_id FK
        text anamnesis_enc
        text objective_exam_enc
        text diagnosis_enc
        text therapy_enc
        text follow_up_enc
        timestamp started_at
        timestamp ended_at
        text clinician_id FK
    }
    QUEUE_TICKET {
        text id PK
        text clinic_id FK
        text patient_id FK
        text number
        text status
        timestamp issued_at
        timestamp called_at
    }
    PRESCRIPTION {
        text id PK
        text opd_visit_id FK
        text kind
        text payload_json_enc
        text status
        timestamp issued_at
        text issued_by FK
        text document_id FK
    }
    LAB_TEST {
        text id PK
        text code
        text name_key
        text specimen
        text unit
        text result_type
        bool active
    }
    LAB_REFERENCE_RANGE {
        text id PK
        text lab_test_id FK
        text sex
        int age_min
        int age_max
        numeric low
        numeric high
        text critical_low
        text critical_high
        text unit
    }
    SERVICE_REQUEST {
        text id PK
        text encounter_id FK
        text kind
        text priority
        text status
        text requested_by FK
        timestamp requested_at
        text clinical_question_enc
        text er_access_id FK
        int triage_priority
    }
    SERVICE_REQUEST_ITEM {
        text id PK
        text request_id FK
        text lab_test_id FK
        text status
        text specimen_barcode
        timestamp collected_at
        text collected_by
    }
    LAB_RESULT {
        text id PK
        text request_item_id FK
        numeric value_numeric
        text value_text_enc
        text unit
        text flag
        text reference_snapshot
        timestamp resulted_at
        text entered_by FK
        text validated_by FK
        timestamp validated_at
        text report_version_id FK
    }
    IMAGING_STUDY {
        text id PK
        text encounter_id FK
        text modality
        text body_part
        timestamp performed_at
        text technician_id FK
        text report_id FK
        text storage_path
    }
```

**Regole**

- `service_requests.kind`: `LAB`, `IMAGING`, `CONSULTATION`, `PROCEDURE`.
- `priority`: `ROUTINE`, `URGENT`, `STAT`; se l'incontro è un accesso PS, `triage_priority` replica il
  codice colore (Rosso=1 … Bianco=5) per l'ordinamento in laboratorio.
- `lab_results.flag` calcolato confrontando con `lab_reference_ranges` al momento dell'inserimento e
  **fotografato** in `reference_snapshot` (i range possono cambiare, l'esito storico no).
- Risultati fuori range e valori critici sono evidenziati in UI e generano notifica al richiedente.

---

## 10. Dominio: farmacia e magazzino

```mermaid
erDiagram
    SUPPLIER ||--o{ PHARMACY_LOT : "fornisce"
    PHARMACY_ITEM ||--o{ PHARMACY_LOT : "lotti"
    PHARMACY_ITEM ||--o{ STOCK_THRESHOLD : "soglie"
    PHARMACY_LOT ||--o{ STOCK_MOVEMENT : "movimenti"
    DEPARTMENT ||--o{ STOCK_MOVEMENT : "destinazione"
    EMERGENCY_KIT ||--o{ EMERGENCY_KIT_ITEM : "composto"
    EMERGENCY_KIT ||--o{ KIT_CHECK : "controlli"
    PHARMACY_ITEM ||--o{ EMERGENCY_KIT_ITEM : "include"

    SUPPLIER {
        text id PK
        text name
        text vat_number
        text email_enc
        text phone_enc
        bool active
    }
    PHARMACY_ITEM {
        text id PK
        text code
        text name
        text kind
        text unit
        text atc_code
        bool controlled_drug
        bool active
    }
    PHARMACY_LOT {
        text id PK
        text item_id FK
        text lot_number
        date expiry_date
        int quantity_received
        numeric unit_cost
        text supplier_id FK
        text status
    }
    STOCK_MOVEMENT {
        text id PK
        text item_id FK
        text lot_id FK
        text movement_type
        int quantity
        text to_department_id FK
        text to_patient_id FK
        text er_access_id FK
        text reason
        timestamp occurred_at
        text actor_id FK
        text reference_document
    }
    STOCK_THRESHOLD {
        text id PK
        text item_id FK
        text department_id FK
        int min_quantity
        int reorder_quantity
    }
    EMERGENCY_KIT {
        text id PK
        text department_id FK
        text code
        text name
        timestamp last_checked_at
    }
    EMERGENCY_KIT_ITEM {
        text id PK
        text kit_id FK
        text item_id FK
        int required_quantity
    }
    KIT_CHECK {
        text id PK
        text kit_id FK
        timestamp checked_at
        text checked_by FK
        bool complete
        text discrepancies_enc
        text signature_capture_id FK
    }
```

**Regole**

- `stock_movements` append-only: la giacenza è sempre calcolata come somma dei movimenti
  (`v_stock_levels`), mai un contatore aggiornabile a mano. Correzioni = movimento `ADJUSTMENT`
  motivato.
- `movement_type`: `RECEIPT`, `ISSUE_DEPARTMENT`, `ISSUE_PATIENT`, `ISSUE_ER`, `RETURN`,
  `DISPOSAL_EXPIRED`, `ADJUSTMENT_INVENTORY`.
- Alert: `expiry_date` entro 90 giorni, giacenza sotto `min_quantity`, kit incompleto.

---

## 11. Dominio: materno-infantile e vaccinazioni

```mermaid
erDiagram
    PATIENT ||--o{ PREGNANCY : "gravidanza"
    PREGNANCY ||--o{ PRENATAL_VISIT : "controlli"
    PREGNANCY ||--o| DELIVERY : "parto"
    DELIVERY ||--o| NEWBORN : "neonato"
    NEWBORN }o--|| PATIENT : "diventa_paziente"
    PATIENT ||--o{ VACCINATION : "riceve"
    VACCINE ||--o{ VACCINATION : "tipo"
    VACCINATION ||--o{ VACCINATION_CERTIFICATE : "certifica"

    PREGNANCY {
        text id PK
        text patient_id FK
        date lmp
        date edd
        int gravida
        int para
        text risk_level
        text status
        timestamp started_at
    }
    PRENATAL_VISIT {
        text id PK
        text pregnancy_id FK
        timestamp visited_at
        numeric weight_kg
        int pa_systolic
        int pa_diastolic
        int gestational_week
        text findings_enc
        text clinician_id FK
        text encounter_id FK
    }
    DELIVERY {
        text id PK
        text pregnancy_id FK
        timestamp started_at
        timestamp delivered_at
        text mode
        int gestational_week
        text complications_enc
        text midwife_id FK
        text clinician_id FK
        text admission_id FK
    }
    NEWBORN {
        text id PK
        text delivery_id FK
        text patient_id FK
        int apgar_1
        int apgar_5
        numeric weight_g
        numeric length_cm
        text sex
        text outcome
    }
    VACCINE {
        text id PK
        text code
        text name_key
        int doses_required
        int interval_days
        bool active
    }
    VACCINATION {
        text id PK
        text patient_id FK
        text vaccine_id FK
        int dose_number
        date administered_on
        text lot_number
        text site
        text administered_by FK
        text encounter_id FK
        text notes_enc
    }
    VACCINATION_CERTIFICATE {
        text id PK
        text patient_id FK
        text document_id FK
        text kind
        timestamp issued_at
        text issued_by
    }
```

**Regole**

- `pregnancy.status`: `ACTIVE`, `DELIVERED`, `MISCARRIAGE`, `TERMINATED`, `CLOSED`.
- Età gestazionale e `edd` calcolate da `lmp` (o da ecografia, se registrata) — sempre modificabili
  dal clinico, mai sovrascritte in automatico.
- Il neonato diventa un `patients` separato, collegato tramite `newborns.patient_id` e
  `next_of_kin` verso la madre.

---

## 12. Dominio: fatturazione e cassa

```mermaid
erDiagram
    PRICE_LIST ||--o{ PRICE_ITEM : "voci"
    CHARGE ||--o{ CHARGE_ITEM : "righe"
    CHARGE ||--o{ PAYMENT : "incassi"
    CHARGE ||--o| INVOICE : "fattura"
    CASH_SESSION ||--o{ PAYMENT : "raccoglie"
    PRICE_ITEM ||--o{ CHARGE_ITEM : "prezzo"
    PATIENT ||--o{ CHARGE : "deve"

    PRICE_LIST {
        text id PK
        text code
        text name
        date valid_from
        date valid_to
        bool active
    }
    PRICE_ITEM {
        text id PK
        text price_list_id FK
        text code
        text description_key
        numeric amount
        text kind
        bool ticket_applicable
    }
    CHARGE {
        text id PK
        text patient_id FK
        text encounter_id FK
        text er_access_id FK
        text status
        numeric total_amount
        numeric paid_amount
        timestamp opened_at
        timestamp closed_at
        text created_by
    }
    CHARGE_ITEM {
        text id PK
        text charge_id FK
        text price_item_id FK
        text description
        int quantity
        numeric unit_amount
        numeric amount
        bool ticket_exempt
        text exemption_code_id FK
    }
    PAYMENT {
        text id PK
        text charge_id FK
        text method
        numeric amount
        timestamp paid_at
        text cash_session_id FK
        text receipt_number
        text received_by FK
        text notes_enc
    }
    INVOICE {
        text id PK
        text charge_id FK
        text number
        text fiscal_data_json_enc
        numeric amount
        timestamp issued_at
        text document_id FK
        text status
    }
    CASH_SESSION {
        text id PK
        text cashier_id FK
        timestamp opened_at
        timestamp closed_at
        numeric opening_float
        numeric counted_total
        numeric expected_total
        numeric difference
        text status
        text notes_enc
    }
```

**Regole**

- `charges.status`: `OPEN`, `CLOSED`, `VOID`.
- Ticket PS: creato automaticamente alla chiusura dell'accesso se `er_closures.ticket_due` e il
  paziente non è esente (verifica su `patient_exemptions` alla data dell'accesso).
- `payments` append-only; rimborso = pagamento negativo tipizzato, non cancellazione.
- Chiusura cassa: somma dei pagamenti della sessione confrontata con il contato, differenza
  registrata e firmata; una sessione chiusa non si riapre.

---

## 13. Vista logica unificata dello storico paziente

`GET /api/v1/patients/{id}/timeline` non è una tabella: è una vista applicativa che unisce, ordinati
per data, gli eventi di:

`encounters` (apertura/chiusura), `er_accesses` (accettazione, triage, chiusura), `admissions`
(ricovero, trasferimento, dimissione), `opd_visits`, `service_requests` + `lab_results`,
`reports` firmati, `clinical_documents`, `er_notes`, `prescriptions`, `vaccinations`,
`pregnancy/delivery`.

Motivo: nessuna duplicazione di contenuti clinici in una tabella "timeline", che diventerebbe una
seconda fonte di verità. Le viste SQL (`v_patient_timeline`) sono usate solo per statistiche e
registro PS.

---

## 14. Vincoli, trigger e indici

### 14.1 Trigger di immutabilità (creati in migrazione, verificati nei test)

| Tabella | Trigger | Effetto |
|---------|---------|---------|
| `audit_log` | `BEFORE UPDATE`, `BEFORE DELETE` | `RAISE(ABORT, 'audit_log is append-only')` |
| `er_notes` | idem | idem |
| `clinical_notes` | idem | idem |
| `er_medication_admins` | idem | idem |
| `report_signatures` | idem | idem |
| `document_signatures` | idem | idem |
| `payments` | idem | idem |
| `stock_movements` | idem | idem |
| `er_state_transitions` | idem | idem |
| `report_versions` | `BEFORE UPDATE` quando `OLD.status IN ('VALIDATED','SIGNED','RECTIFIED')` o quando cambia `body_hash` | `RAISE(ABORT, 'signed report version is immutable')` |
| `report_versions` | `BEFORE DELETE` | `RAISE(ABORT)` |
| `document_versions` | come `report_versions` | idem |

Eccezione controllata: `report_versions` può passare da `DRAFT` a `IN_VALIDATION` e da
`IN_VALIDATION` a `VALIDATED`/`DRAFT` (solo `status`), mai modificarne il contenuto.

### 14.2 Check constraint rilevanti

```sql
-- triage: motivazione obbligatoria se il codice assegnato differisce dal suggerimento
CHECK (code_assigned = code_suggested OR length(coalesce(override_reason,'')) >= 10)

-- triage: ranges fisiologici ammessi (validazione "soft" lato UI, hard lato DB)
CHECK (pa_systolic IS NULL OR pa_systolic BETWEEN 40 AND 300)
CHECK (heart_rate IS NULL OR heart_rate BETWEEN 20 AND 250)
CHECK (spo2 IS NULL OR spo2 BETWEEN 50 AND 100)
CHECK (pain_nrs IS NULL OR pain_nrs BETWEEN 0 AND 10)
CHECK (gcs_total IS NULL OR gcs_total BETWEEN 3 AND 15)

-- accesso PS: nessuna chiusura senza timestamp di chiusura e viceversa
CHECK ((state IN ('DISCHARGED','ADMITTED','TRANSFERRED','DECEASED',
                  'LEFT_BEFORE_VISIT','LEFT_DURING_CARE','REFUSED_CARE')
        AND closed_at IS NOT NULL)
    OR (state NOT IN ('DISCHARGED','ADMITTED','TRANSFERRED','DECEASED',
                      'LEFT_BEFORE_VISIT','LEFT_DURING_CARE','REFUSED_CARE')
        AND closed_at IS NULL))

-- referto: una versione rettificata deve indicare la versione rettificata
CHECK (status <> 'RECTIFIED' OR addendum_of_version_id IS NOT NULL)

-- paziente fuso: deve indicare il target
CHECK (status <> 'MERGED' OR merged_into_id IS NOT NULL)

-- protocollo: numerazione positiva e monotona per ambito/anno
UNIQUE (scope, year, number)
```

### 14.3 Indici principali

```sql
-- ricerca paziente
CREATE INDEX ix_patient_search ON patients(search_normalized);
CREATE INDEX ix_patient_chart ON patients(chart_number);
CREATE UNIQUE INDEX ux_patient_fc ON patients(fiscal_code_bidx)
    WHERE fiscal_code_bidx IS NOT NULL AND status <> 'MERGED';
CREATE VIRTUAL TABLE patient_fts USING fts5(
    last_name, first_name, aliases,
    content='patients', content_rowid='rowid', tokenize='trigram'
);

-- tabellone PS
CREATE INDEX ix_er_state ON er_accesses(state, current_triage_code, registered_at);
CREATE INDEX ix_er_open ON er_accesses(registered_at) WHERE closed_at IS NULL;
CREATE INDEX ix_er_room ON er_accesses(current_room_id) WHERE closed_at IS NULL;
CREATE INDEX ix_er_triage_access ON er_triages(er_access_id, sequence DESC);

-- stato paziente
CREATE UNIQUE INDEX ux_patient_status ON patient_status(patient_id);
CREATE INDEX ix_status_location ON patient_status(location_type, department_id);
CREATE INDEX ix_status_history_patient ON patient_status_history(patient_id, from_at DESC);

-- ricoveri
CREATE INDEX ix_admission_open ON admissions(admitted_at)
    WHERE discharged_at IS NULL;
CREATE INDEX ix_bed_assignment_active ON bed_assignments(bed_id)
    WHERE to_at IS NULL;

-- referti
CREATE INDEX ix_report_patient ON reports(patient_id, created_at DESC);
CREATE INDEX ix_report_status ON reports(status, kind);

-- audit
CREATE INDEX ix_audit_patient ON audit_log(patient_id, occurred_at DESC);
CREATE INDEX ix_audit_actor ON audit_log(actor_id, occurred_at DESC);
CREATE INDEX ix_audit_entity ON audit_log(entity, entity_id);

-- laboratorio / richieste
CREATE INDEX ix_request_status ON service_requests(status, priority);
CREATE INDEX ix_result_item ON lab_results(request_item_id);

-- protocollo
CREATE UNIQUE INDEX ux_protocol_scope_year ON protocol_sequences(scope, year);
```

### 14.4 Cosa **non** è nel database

- Nessun blob di PDF nelle tabelle: i file stanno in `storage/` con percorso e SHA-256; il database
  conserva metadati e hash. Backup = database + directory `storage/` (entrambi cifrati).
- Nessuna vista materializzata: le statistiche si calcolano con query indicizzate e cache in memoria
  TTL 60 s (`stats`), ricalcolabili in ogni momento.
- Nessun dato di sessione in chiaro: solo hash dei refresh token.

---

## 15. Ordine di creazione delle migrazioni (piano)

| Migrazione | Contenuto | Fase |
|------------|-----------|------|
| `0001_core` | organization, users, roles, permissions, sessions, audit, config, departments, rooms, beds, trigger audit | 1 |
| `0002_patients` | patients, identifiers, alerts, next_of_kin, merges, consents, status(+history), FTS, trigger | 2 |
| `0003_adt` | encounters, admissions, bed_assignments, transfers, diagnoses, interventions, notes, observations | 3 |
| `0004_er` | er_accesses, triages, transitions, notes, meds, procedures, consultations, assignments, closures, triage_codes, regime trigger | 4 |
| `0005_reports` | reports, versions, signatures, attachments, deliveries, templates, immutability triggers | 6 |
| `0006_documents` | clinical_documents, versions, templates, artifacts, signature_capture, protocol | 7–8 |
| `0007_bureaucracy` | flows, notifications, deadlines, archive, retention, exemptions | 8 |
| `0008_opd_lab` | clinics, slots, appointments, queue, prescriptions, lab catalog, requests, results, imaging | 10 |
| `0009_pharmacy` | suppliers, items, lots, movements, thresholds, kits | 11 |
| `0010_billing_maternal` | price lists, charges, payments, invoices, cash, pregnancies, deliveries, vaccinations | 12 |
| `0011_stats_indexes` | indici analitici, eventuali tabelle di aggregazione giornaliera | 13 |
