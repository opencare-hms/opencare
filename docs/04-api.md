# OpenCare — API REST (Fase 0)

Base: `/api/v1` — OpenAPI generato da FastAPI su `/api/v1/openapi.json`, documentazione su
`/api/v1/docs` (disabilitabile in produzione). Autenticazione: `Authorization: Bearer <access_token>`.

## 1. Convenzioni trasversali

| Aspetto | Regola |
|---------|--------|
| Formato | JSON UTF-8; date/ore ISO 8601 UTC (`2026-11-25T14:03:11.240Z`) |
| ID | ULID come stringa (26 char) |
| Paginazione | `?limit=25&cursor=<opaque>`; risposta `{ items: [...], next_cursor, has_more }`. Nessun `offset` nelle liste cliniche |
| Ordinamenti | `?sort=field` / `-field`; whitelist per endpoint |
| Filtri | query param espliciti, documentati; nessun filtro arbitrario |
| Idempotenza | header `Idempotency-Key` obbligatorio su creazione accesso PS, invio batch offline, emissione documenti, pagamenti |
| Concorrenza ottimistica | `ETag` sulle risorse cliniche modificabili; `If-Match` obbligatorio per `PATCH`/transizioni (409/412 se obsoleto) |
| Errori | `{ "error": { "code": "...", "params": {...}, "request_id": "...", "details": [...] } }` |
| Codici | 400 validazione, 401 non autenticato, 403 permesso/BTG, 404, 409 conflitto di stato, 412 `If-Match`, 422 regola di dominio, 429 rate limit, 503 manutenzione |
| i18n | il backend non restituisce frasi: solo `code` + `params`; la UI traduce |
| Audit | ogni lettura di dato clinico produce audit; header `X-Audit-Context` opzionale con motivo |
| Multi-struttura | il filtro `organization_id` è implicito nell'utente autenticato, mai accettato dal client |

### 1.1 Errori di dominio ricorrenti

| `code` | HTTP | Significato |
|--------|------|-------------|
| `auth.invalid_credentials` | 401 | credenziali errate |
| `auth.session_expired` | 401 | access token scaduto (il client tenta il refresh) |
| `auth.btg_required` | 403 | serve break-the-glass con motivazione |
| `auth.forbidden` | 403 | permesso mancante |
| `er.transition_invalid` | 409 | transizione di stato non ammessa |
| `er.transition_guard_failed` | 422 | mancano prerequisiti (dettaglio in `details`) |
| `er.access_immutable` | 409 | tentativo di modifica su accesso chiuso |
| `er.triage_override_reason_required` | 422 | codice diverso dal suggerimento senza motivazione |
| `report.version_immutable` | 409 | versione firmata non modificabile |
| `report.signature_invalid` | 422 | hash/firma non coerenti |
| `patient.duplicate_suspected` | 409 | duplicato probabile, serve conferma esplicita |
| `patient.identity_not_confirmed` | 422 | operazione riservata a identità confermata |
| `protocol.sequence_conflict` | 409 | collisione numerazione (retry idempotente) |
| `documents.template_invalid` | 422 | variabili mancanti/non dichiarate |
| `pharmacy.insufficient_stock` | 422 | giacenza insufficiente |
| `billing.cash_session_closed` | 409 | sessione di cassa chiusa |
| `offline.batch_conflict` | 409 | conflitto di sincronizzazione da verificare |

---

## 2. Autenticazione e sicurezza

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| POST | `/auth/login` | pubblico (rate limited) | `{username, password}` → `{access_token, expires_in, user}` + cookie refresh |
| POST | `/auth/refresh` | cookie + `X-CSRF-Token` | rotazione refresh, rilevamento riuso |
| POST | `/auth/logout` | autenticato | revoca sessione corrente |
| GET | `/auth/me` | autenticato | utente, ruoli, permessi effettivi, reparti |
| POST | `/auth/password/change` | autenticato | richiede password attuale |
| GET | `/auth/sessions` | autenticato | sessioni attive dell'utente |
| DELETE | `/auth/sessions/{id}` | autenticato | revoca |
| POST | `/auth/break-glass` | `security.btg.request` | `{patient_id, reason, scope, duration_minutes}` |
| DELETE | `/auth/break-glass/{id}` | `security.btg.request` | revoca anticipata |
| GET | `/admin/security/btg` | `admin.security.btg.read` | elenco utilizzi, motivo, durata |

---

## 3. Anagrafica pazienti

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/patients` | `patient.read` | `q`, `sex`, `birth_year`, `status`, `include_merged`, `cursor`; target < 300 ms |
| POST | `/patients` | `patient.create` | creazione anagrafica completa; 409 se duplicato sospetto salvo `force=true` |
| POST | `/patients/provisional` | `patient.create_provisional` | paziente non identificato, restituisce `provisional_code` |
| GET | `/patients/{id}` | `patient.read` | scheda completa (banner allerte inclusi) |
| PATCH | `/patients/{id}` | `patient.update` | richiede `If-Match`; identità confermata |
| POST | `/patients/{id}/confirm-identity` | `patient.identity.confirm` | conferma identità provvisoria + dati reali |
| POST | `/patients/{id}/identifiers` | `patient.update` | CF, tessera, STP/ENI |
| DELETE | `/patients/{id}/identifiers/{iid}` | `patient.update` | soft void con motivo |
| GET | `/patients/duplicates` | `patient.merge.read` | candidati per nome/CF/data di nascita |
| POST | `/patients/merge/preview` | `patient.merge.read` | impatto della fusione (incontri, documenti) |
| POST | `/patients/merge` | `patient.merge.execute` | `{source_id, target_id, reason, confirm_token}` |
| POST | `/patients/merge/{id}/undo` | `patient.merge.execute` | entro finestra configurabile |
| GET | `/patients/{id}/timeline` | `patient.read` | storico unificato paginato |
| GET | `/patients/{id}/documents` | `patient.read` | documenti e referti |
| GET | `/patients/{id}/alerts` | `patient.read` | allerte attive/storiche |
| POST | `/patients/{id}/alerts` | `patient.alert.manage` | crea allerta (allergia, isolamento, DNR…) |
| PATCH | `/patients/{id}/alerts/{aid}` | `patient.alert.manage` | chiude/modifica con motivo |
| GET | `/patients/{id}/consents` | `patient.read` | consensi e revoche |
| POST | `/patients/{id}/consents` | `patient.consent.manage` | registra consenso/revoca con documento |
| GET | `/patients/{id}/status` | `patient.read` | stato generale + condizione clinica |
| PUT | `/patients/{id}/status` | `patient.status.override` | override manuale con motivo |
| GET | `/patients/{id}/exemptions` | `patient.read` | esenzioni |
| POST | `/patients/{id}/exemptions` | `billing.exemption.manage` | |
| POST | `/patients/{id}/gdpr/anonymize` | `gdpr.erase` | anonimizzazione; richiede override se documenti soggetti a conservazione |

---

## 4. Reparti, letti, ricoveri (ADT)

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/adt/board` | `adt.read` | mappa letti: reparti, stanze, letti, occupazione, paziente corrente |
| GET | `/adt/departments/{id}/beds` | `adt.read` | dettaglio reparto |
| GET | `/adt/beds/{id}/history` | `adt.read` | occupazioni storiche |
| POST | `/adt/beds/{id}/block` | `adt.bed.manage` | blocco (manutenzione/isolamento) |
| DELETE | `/adt/beds/{id}/block` | `adt.bed.manage` | sblocco |
| POST | `/adt/admissions` | `adt.admission.create` | ricovero ordinario/DH/urgenza; da PS richiede `er_access_id` |
| GET | `/adt/admissions` | `adt.read` | filtri reparto/stato/data |
| GET | `/adt/admissions/{id}` | `adt.read` | cartella di ricovero |
| POST | `/adt/admissions/{id}/transfer` | `adt.transfer` | cambio reparto/letto con motivo |
| POST | `/adt/admissions/{id}/discharge` | `adt.admission.discharge` | tipo, esito, diagnosi ICD, SDO |
| POST | `/adt/admissions/{id}/discharge/cancel` | `adt.admission.discharge` | annulla dimissione avviata |
| GET/POST | `/adt/admissions/{id}/diagnoses` | `adt.read` / `adt.clinical.record` | diagnosi ICD-10/ICD-9-CM |
| GET/POST | `/adt/admissions/{id}/interventions` | `adt.read` / `adt.clinical.record` | interventi |
| GET/POST | `/adt/admissions/{id}/notes` | `adt.read` / `adt.clinical.record` | diario clinico (append-only) |
| GET/POST | `/adt/admissions/{id}/handovers` | `adt.read` / `adt.nursing.record` | consegne infermieristiche |
| GET/POST | `/adt/admissions/{id}/observations` | `adt.read` / `adt.clinical.record` | parametri vitali |
| GET | `/adt/admissions/{id}/summary.pdf` | `adt.read` | riepilogo di ricovero (PDF) |

---

## 5. Pronto Soccorso

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| POST | `/er/accesses` | `er.access.create` | accettazione rapida (< 30 s); `existing_patient_id` oppure dati minimi; `Idempotency-Key` |
| POST | `/er/accesses/anonymous` | `er.access.create` | emergenza: paziente provvisorio automatico |
| GET | `/er/accesses` | `er.access.read` | filtri `state`, `color`, `room_id`, `open=true`, `from`, `to` |
| GET | `/er/accesses/{id}` | `er.access.read` | scheda accesso completa |
| PATCH | `/er/accesses/{id}` | `er.access.update` | dati non clinici (es. accompagnatore); 409 se chiuso |
| POST | `/er/accesses/{id}/triage` | `er.triage.create` | scheda triage + codice; calcola suggerimento se assente |
| GET | `/er/accesses/{id}/triage/suggestion` | `er.triage.create` | suggerimento + regole attivate (nessuna scrittura) |
| GET | `/er/accesses/{id}/triage/history` | `er.access.read` | tutti i triage/ritriage |
| POST | `/er/accesses/{id}/retriage` | `er.triage.create` | nuova valutazione periodica |
| POST | `/er/accesses/{id}/transitions` | dipende dalla transizione | `{to_state, reason, payload}`; 409/422 se non valida |
| GET | `/er/accesses/{id}/state-history` | `er.access.read` | transizioni con durate |
| POST | `/er/accesses/{id}/assign` | `er.access.assign` | sala/postazione + medico |
| POST | `/er/accesses/{id}/notes` | `er.clinical.record` | nota diario (immutabile) |
| POST | `/er/accesses/{id}/notes/{note_id}/correction` | `er.clinical.record` | nota di rettifica collegata |
| POST | `/er/accesses/{id}/observations` | `er.clinical.record` | parametri (con NEWS2/GCS calcolati) |
| POST | `/er/accesses/{id}/medications` | `er.clinical.record` | terapia somministrata (scarico farmacia) |
| POST | `/er/accesses/{id}/procedures` | `er.clinical.record` | procedure |
| POST | `/er/accesses/{id}/consultations` | `er.clinical.record` | richiesta consulenza |
| PATCH | `/er/accesses/{id}/consultations/{cid}` | `er.clinical.record` | esito consulenza |
| POST | `/er/accesses/{id}/family-communications` | `er.clinical.record` | comunicazioni ai familiari |
| POST | `/er/accesses/{id}/requests` | `lab.request.create` | esami (priorità da codice colore) |
| POST | `/er/accesses/{id}/closure` | `er.access.close` | esito + dati verbale + ticket |
| GET | `/er/accesses/{id}/closure` | `er.access.read` | dati chiusura |
| GET | `/er/accesses/{id}/timeline.pdf` | `er.access.read` | timeline stampabile |
| GET | `/er/board` | `er.access.read` | snapshot tabellone (pazienti, attese, sale, boarding) |
| GET | `/er/stream` | `er.access.read` | **SSE** eventi tabellone; supporta `Last-Event-ID` |
| GET | `/er/metrics` | `er.stats.read` | porta-triage, triage-visita, permanenza, abbandoni, mix colori |
| GET | `/er/overcrowding` | `er.access.read` | soglie, livello, reparti critici |
| GET | `/er/register` | `er.register.read` | registro PS per periodo |
| GET | `/er/register/export` | `er.register.read` | CSV/XLSX del registro |
| POST | `/er/emergency-batch` | `er.access.create` | sincronizzazione accessi offline (idempotente, conflitti segnalati) |
| GET | `/er/offline/conflicts` | `er.access.update` | coda "Da verificare" |

### 5.1 Configurazione triage (amministrazione)

| Metodo | Path | Permesso |
|--------|------|----------|
| GET/POST | `/config/triage-codes` | `admin.config.read` / `admin.config.write` |
| PATCH | `/config/triage-codes/{id}` | `admin.config.write` (i target nuovi valgono dal triage successivo) |
| GET/POST | `/config/triage-rules` | `admin.config.read` / `admin.config.write` |
| PATCH/DELETE | `/config/triage-rules/{id}` | `admin.config.write` |
| POST | `/config/triage-rules/simulate` | `admin.config.write` — dry-run su un set di parametri |
| GET/POST | `/config/fast-tracks` | `admin.config.read` / `admin.config.write` |
| GET/POST | `/config/er-rooms` | `admin.config.read` / `admin.config.write` |
| GET/POST | `/er/emergency-kit-checks` | `pharmacy.kit.check` |

---

## 6. Refertazione

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/reports` | `report.read` | filtri paziente, encounter, tipo, stato, periodo |
| POST | `/reports` | `report.create` | crea bozza da modello (`template_id`) |
| GET | `/reports/{id}` | `report.read` | metadati + versione corrente |
| GET | `/reports/{id}/versions` | `report.read` | elenco versioni (storico completo) |
| POST | `/reports/{id}/versions` | `report.version.edit` | nuova bozza (solo da `DRAFT`/`RECTIFIED`) |
| GET | `/reports/{id}/versions/{v}` | `report.read` | contenuto versione |
| PATCH | `/reports/{id}/versions/{v}` | `report.version.edit` | solo `DRAFT`; 409 `report.version_immutable` |
| POST | `/reports/{id}/versions/{v}/submit` | `report.version.submit` | → `IN_VALIDATION` |
| POST | `/reports/{id}/versions/{v}/return` | `report.version.review` | → `DRAFT` con motivo |
| POST | `/reports/{id}/versions/{v}/validate` | `report.version.validate` | → `VALIDATED` |
| POST | `/reports/{id}/versions/{v}/sign` | `report.version.sign` | `{signature_method, otp?}` → firma + hash + PDF |
| POST | `/reports/{id}/versions/{v}/addendum` | `report.version.rectify` | nuova versione `RECTIFIED` |
| POST | `/reports/{id}/versions/{v}/cancel` | `report.version.cancel` | annullamento motivato |
| GET | `/reports/{id}/versions/{v}/pdf` | `report.read` | PDF firmato (immutabile) |
| GET | `/reports/{id}/versions/{v}/verify` | `report.read` | verifica hash/firma |
| POST | `/reports/{id}/deliveries` | `report.deliver` | consegna (stampa, download protetto, email se abilitata) |
| GET | `/reports/{id}/deliveries` | `report.read` | registro consegne |
| GET | `/reports/templates` | `report.read` | modelli per specialità |
| GET | `/reports/templates/{id}` | `report.read` | campi strutturati, frasi predefinite |
| POST | `/reports/preview` | `report.create` | anteprima PDF/HTML senza salvataggio |
| GET | `/reports/phrases` | `report.read` | frasi predefinite/macro per utente e specialità |

---

## 7. Documenti, modulistica, firme

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/documents` | `document.read` | filtri paziente, tipo, stato, protocollo |
| POST | `/documents` | `document.create` | compilazione da modello versionato |
| GET | `/documents/{id}` | `document.read` | metadati + versione corrente |
| GET | `/documents/{id}/versions` | `document.read` | versioni |
| POST | `/documents/{id}/versions` | `document.edit` | nuova versione (bozza) |
| POST | `/documents/{id}/issue` | `document.issue` | emissione: assegna protocollo, congela contenuto |
| POST | `/documents/{id}/sign` | `document.sign` | firma (semplice/OTP/FEA), hash, PDF |
| POST | `/documents/{id}/cancel` | `document.cancel` | annullamento motivato |
| GET | `/documents/{id}/pdf` | `document.read` | PDF |
| POST | `/documents/{id}/signature-capture` | `document.sign` | firma grafometrica opzionale (canvas + hash) |
| GET | `/documents/catalog` | `document.read` | catalogo moduli precaricato |
| GET | `/document-templates` | `admin.templates.read` | elenco con versioni |
| POST | `/document-templates` | `admin.templates.write` | nuovo modello |
| POST | `/document-templates/{id}/versions` | `admin.templates.write` | nuova versione (Jinja2 + schema variabili) |
| POST | `/document-templates/{id}/versions/{v}/publish` | `admin.templates.write` | pubblica (le bozze restano) |
| POST | `/document-templates/{id}/preview` | `admin.templates.write` | render con dati di esempio |
| GET | `/document-templates/variables` | `admin.templates.read` | variabili disponibili documentate |

---

## 8. Burocrazia e flussi

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/protocol/register` | `protocol.read` | registro per anno/tipo |
| GET | `/protocol/register/export` | `protocol.read` | CSV |
| GET | `/protocol/sequences` | `admin.config.read` | stato numerazioni |
| PATCH | `/protocol/sequences/{id}` | `admin.config.write` | solo `prefix`/`next_value` con motivazione |
| POST | `/flows/{flow_type}/build` | `flow.build` | SDO, ER_ACCESSI, VACCINAZIONI, MORBILITA |
| GET | `/flows/exports` | `flow.read` | elenco esportazioni |
| GET | `/flows/exports/{id}` | `flow.read` | dettaglio + issue |
| POST | `/flows/exports/{id}/validate` | `flow.validate` | controlli di completezza |
| GET | `/flows/exports/{id}/download` | `flow.read` | CSV/XML generato |
| POST | `/flows/exports/{id}/close` | `flow.validate` | chiude l'invio (registra data e hash) |
| GET/POST | `/notifications` | `notification.read` / `notification.create` | malattie infettive, INAIL, autorità giudiziaria, violenza |
| PATCH | `/notifications/{id}` | `notification.create` | esito invio |
| GET | `/compliance/deadlines` | `compliance.read` | scadenzario |
| PATCH | `/compliance/deadlines/{id}` | `compliance.manage` | completa/riprogramma |
| GET/POST | `/archive/items` | `archive.read` / `archive.create` | archivio documentale |
| GET | `/archive/search` | `archive.read` | full text + tag + categoria |
| POST | `/archive/items/{id}/tags` | `archive.create` | tag |
| GET/POST | `/archive/tags` | `archive.read` / `archive.create` | |
| GET/POST | `/retention-rules` | `admin.config.read` / `admin.config.write` | regole di conservazione/scarto |
| POST | `/retention/run` | `retention.execute` | esegue lo scarto ammesso, con report |
| GET/POST | `/exemptions` | `billing.exemption.manage` | catalogo esenzioni |
| GET/POST | `/insurance-agreements` | `billing.manage` | assicurazioni e convenzioni |

---

## 9. Stato generale e ricerca "dov'è ora"

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/status/board` | `patient.read` | pazienti presenti per reparto/luogo |
| GET | `/status/locate` | `patient.read` | `q` → luogo corrente del paziente |
| GET | `/status/events` | `patient.read` | feed cambi stato (polling o SSE dedicato) |
| GET | `/patients/{id}/status/history` | `patient.read` | storico luoghi e condizioni |

---

## 10. Ambulatorio e agenda

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET/POST | `/opd/clinics` | `opd.read` / `admin.config.write` | ambulatori e specialità |
| GET | `/opd/agenda` | `opd.read` | per medico/ambulatorio/data |
| POST | `/opd/slots` | `opd.schedule` | genera slot |
| PATCH/DELETE | `/opd/slots/{id}` | `opd.schedule` | modifica/annulla slot libero |
| POST | `/opd/appointments` | `opd.book` | prenotazione |
| PATCH | `/opd/appointments/{id}` | `opd.book` | sposta/annulla con motivo |
| POST | `/opd/appointments/{id}/check-in` | `opd.checkin` | emette ticket coda |
| GET | `/opd/queue` | `opd.read` | coda pazienti |
| POST | `/opd/visits` | `opd.visit.create` | apre visita da appuntamento o accesso diretto |
| GET | `/opd/visits/{id}` | `opd.read` | cartella ambulatoriale |
| POST | `/opd/visits/{id}/close` | `opd.visit.create` | chiude con diagnosi e follow-up |
| POST | `/opd/visits/{id}/prescriptions` | `opd.prescribe` | prescrizioni (con documento) |
| GET/POST | `/opd/visits/{id}/follow-ups` | `opd.read` / `opd.book` | follow-up |

---

## 11. Laboratorio e diagnostica

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET/POST | `/lab/tests` | `lab.read` / `lab.catalog.manage` | catalogo esami |
| PATCH | `/lab/tests/{id}` | `lab.catalog.manage` | |
| GET/POST | `/lab/tests/{id}/ranges` | `lab.read` / `lab.catalog.manage` | intervalli di riferimento |
| GET | `/lab/requests` | `lab.read` | code di lavoro, filtri priorità/PS |
| POST | `/lab/requests` | `lab.request.create` | richiesta da qualunque modulo |
| GET | `/lab/requests/{id}` | `lab.read` | dettaglio + voci |
| POST | `/lab/requests/{id}/accept` | `lab.work` | presa in carico |
| POST | `/lab/requests/{id}/collect` | `lab.work` | prelievo, barcode |
| POST | `/lab/requests/{id}/results` | `lab.result.enter` | inserimento risultati (flag calcolati) |
| POST | `/lab/requests/{id}/validate` | `lab.result.validate` | validazione + referto |
| POST | `/lab/requests/{id}/cancel` | `lab.request.create` | motivo |
| GET | `/lab/results/series` | `lab.read` | `patient_id`, `test_code` → serie storica per grafici |
| POST | `/imaging/studies` | `imaging.create` | studio radiologico |
| POST | `/imaging/studies/{id}/attachments` | `imaging.create` | immagini/PDF |
| GET | `/imaging/studies/{id}` | `imaging.read` | dettaglio + referto collegato |

---

## 12. Farmacia e magazzino

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET/POST | `/pharmacy/items` | `pharmacy.read` / `pharmacy.catalog.manage` | farmaci e dispositivi |
| PATCH | `/pharmacy/items/{id}` | `pharmacy.catalog.manage` | |
| GET/POST | `/pharmacy/lots` | `pharmacy.read` / `pharmacy.stock.manage` | lotti, scadenze |
| POST | `/pharmacy/movements` | `pharmacy.stock.manage` | carico/scarico/trasferimento/inventario |
| GET | `/pharmacy/stock` | `pharmacy.read` | giacenze calcolate, per reparto |
| GET | `/pharmacy/alerts` | `pharmacy.read` | scadenze, sotto soglia, kit incompleti |
| GET/POST | `/pharmacy/thresholds` | `pharmacy.read` / `pharmacy.catalog.manage` | soglie minime |
| GET/POST | `/pharmacy/emergency-kits` | `pharmacy.read` / `pharmacy.catalog.manage` | kit PS |
| POST | `/pharmacy/emergency-kits/{id}/checks` | `pharmacy.kit.check` | controllo periodico firmato |
| GET | `/pharmacy/reports/consumption` | `pharmacy.read` | consumi per reparto/periodo |
| GET/POST | `/pharmacy/suppliers` | `pharmacy.read` / `pharmacy.catalog.manage` | fornitori |

---

## 13. Materno-infantile e vaccinazioni

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| POST | `/maternal/pregnancies` | `maternal.manage` | apertura gravidanza |
| GET | `/maternal/pregnancies/{id}` | `maternal.read` | |
| POST | `/maternal/pregnancies/{id}/visits` | `maternal.manage` | visita prenatale |
| POST | `/maternal/pregnancies/{id}/delivery` | `maternal.delivery` | parto + neonato |
| GET | `/maternal/deliveries/{id}` | `maternal.read` | |
| GET/POST | `/vaccinations` | `vaccination.read` / `vaccination.manage` | anagrafe vaccinale |
| GET | `/vaccinations/due` | `vaccination.read` | richiami in scadenza |
| GET | `/vaccinations/certificate/{patient_id}` | `vaccination.read` | certificato (PDF) |
| GET/POST | `/vaccines` | `vaccination.read` / `admin.config.write` | catalogo vaccini |

---

## 14. Fatturazione e cassa

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET/POST | `/billing/price-lists` | `billing.read` / `billing.manage` | listini |
| POST | `/billing/price-lists/{id}/items` | `billing.manage` | voci |
| POST | `/billing/charges` | `billing.manage` | conto per paziente/ricovero/accesso |
| GET | `/billing/charges/{id}` | `billing.read` | righe, saldo |
| POST | `/billing/charges/{id}/items` | `billing.manage` | aggiunta prestazione |
| POST | `/billing/charges/{id}/ticket` | `billing.manage` | ticket PS (calcolo esenzione) |
| POST | `/billing/charges/{id}/payments` | `billing.cash` | pagamento (parziale ammesso) |
| POST | `/billing/charges/{id}/close` | `billing.manage` | chiusura conto |
| POST | `/billing/invoices` | `billing.invoice` | fattura (PDF) |
| GET | `/billing/invoices/{id}/pdf` | `billing.read` | |
| GET/POST | `/billing/cash-sessions` | `billing.cash` | apertura sessione |
| POST | `/billing/cash-sessions/{id}/close` | `billing.cash` | chiusura con conteggio e differenza |
| GET | `/billing/receipts/{id}/pdf` | `billing.read` | ricevuta |

---

## 15. Statistiche e amministrazione

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/stats/admissions` | `stats.read` | ricoveri, degenza media, occupazione |
| GET | `/stats/er` | `stats.read` | indicatori PS (stessi di `/er/metrics`, aggregati) |
| GET | `/stats/diagnoses` | `stats.read` | diagnosi più frequenti |
| GET | `/stats/mortality` | `stats.read` | registro morbilità/mortalità |
| GET | `/stats/export` | `stats.read` | `format=csv|xlsx|pdf` |
| GET/POST/PATCH | `/admin/users` | `admin.users.read` / `.write` | utenti |
| POST | `/admin/users/{id}/roles` | `admin.users.write` | assegnazione ruoli |
| POST | `/admin/users/{id}/reset-password` | `admin.users.write` | reset con cambio obbligatorio |
| GET/POST/PATCH | `/admin/roles` | `admin.roles.read` / `.write` | ruoli |
| PUT | `/admin/roles/{id}/permissions` | `admin.roles.write` | permessi granulari |
| GET | `/admin/permissions` | `admin.roles.read` | catalogo permessi |
| GET/POST/PATCH | `/admin/departments` | `admin.config.read` / `.write` | reparti |
| GET/POST/PATCH | `/admin/rooms` | `admin.config.read` / `.write` | stanze/sale |
| GET/POST/PATCH | `/admin/beds` | `admin.config.read` / `.write` | letti |
| GET/PATCH | `/admin/parameters` | `admin.config.read` / `.write` | parametri generali |
| GET/PUT | `/admin/organization` | `admin.config.read` / `.write` | dati e logo ospedale |
| GET/POST/PATCH | `/admin/discharge-types` | `admin.config.read` / `.write` | tipi di dimissione |
| GET/POST/PATCH | `/admin/coding-systems` | `admin.config.read` / `.write` | ICD-10, ICD-9-CM |
| GET | `/admin/codes` | `admin.config.read` | ricerca codici diagnosi/procedure |
| GET | `/admin/audit-log` | `admin.audit.read` | consultazione con filtri |
| GET | `/admin/audit-log/verify` | `admin.audit.read` | verifica catena hash |
| POST | `/admin/backup` | `admin.backup` | backup on-demand cifrato |
| GET | `/admin/backups` | `admin.backup` | elenco |
| POST | `/admin/backups/{id}/restore` | `admin.backup` | ripristino (manutenzione, doppia conferma) |
| GET | `/admin/system/info` | `admin.system.read` | versione, migrazioni, spazio, ultimo backup |
| GET | `/health` / `/health/ready` | pubblico | liveness/readiness |

---

## 16. Interoperabilità (opzionale, Fase 13+)

| Metodo | Path | Permesso | Note |
|--------|------|----------|------|
| GET | `/fhir/Patient/{id}` | `fhir.read` | mapping FHIR R4 |
| GET | `/fhir/Encounter/{id}` | `fhir.read` | |
| GET | `/fhir/Observation?patient=` | `fhir.read` | |
| GET | `/fhir/DiagnosticReport/{id}` | `fhir.read` | |
| GET | `/fhir/metadata` | `fhir.read` | CapabilityStatement |

L'export FHIR è un **adattatore in sola lettura**: nessuna scrittura via FHIR in questa versione.

---

## 17. SSE: contratto degli eventi

```
GET /api/v1/er/stream?board=main
Accept: text/event-stream
Last-Event-ID: 018f3c...   (opzionale, replay da outbox_event)

id: 018f3c9a-...
event: er.state.changed
data: {"access_id":"...","from":"TRIAGED","to":"IN_VISIT","at":"...","color":"ORANGE","overdue":false}
```

| Evento | Payload minimo |
|--------|----------------|
| `er.access.created` | access_id, color, state, registered_at, room_id |
| `er.triage.assigned` | access_id, code, target_minutes, overdue |
| `er.state.changed` | access_id, from, to, at, duration_seconds |
| `er.board.overcrowding` | level, occupancy_pct, waiting_count, boarding_count |
| `er.overdue` | access_id, code, waited_minutes, target_minutes |
| `bed.assigned` / `bed.released` | bed_id, department_id, patient_id |
| `patient.status.changed` | patient_id, location_type, department_id, bed_id |
| `report.signed` | report_id, patient_id, kind |
| `heartbeat` | ogni 15 s, mantiene viva la connessione |

Regole: eventi **piccoli e senza dati clinici sensibili** (solo identificativi e stato); il client
ricarica il dettaglio via REST, che è auditato. Nessun dato di diario o diagnosi nel flusso SSE.
