# OpenCare — Macchine a stati (Fase 0)

> Le macchine a stati sono implementate in `backend/opencare/domain/` come tabelle di transizione
> pure (nessun I/O), esposte al service layer e testate con pytest + hypothesis.

## 1. Convenzioni comuni

Ogni transizione dichiara:

| Campo | Significato |
|-------|-------------|
| `from` → `to` | stati coinvolti |
| `permission` | permesso RBAC richiesto (oltre al ruolo) |
| `requires` | campi/oggetti obbligatori perché la transizione sia valida (guard) |
| `effects` | effetti collaterali deterministici (timestamp, eventi, stato paziente) |
| `terminal` | lo stato chiude il ciclo di vita |

Regole trasversali:

1. Ogni transizione scrive una riga in `<dominio>_state_transitions` con `from_state`,
   `to_state`, `reason`, `actor_id`, `actor_role`, `occurred_at`, `duration_seconds`.
2. Le transizioni non elencate sono **rifiutate** con `409 er.transition_invalid` (non "ignorate").
3. I timestamp di ingresso in uno stato sono memorizzati sull'entità principale (es.
   `er_accesses.visit_started_at`) **e** sulla transizione: il tabellone legge i primi, l'audit i
   secondi.
4. Le riaperture (rettifiche) richiedono permesso dedicato, motivazione ≥ 20 caratteri e generano un
   evento di audit `severity=critical`.

---

## 2. Accesso in Pronto Soccorso

### 2.1 Diagramma

```mermaid
stateDiagram-v2
    [*] --> REGISTERED : accettazione
    REGISTERED --> WAITING_TRIAGE : invio a triage
    WAITING_TRIAGE --> TRIAGED : triage completato
    TRIAGED --> IN_VISIT : presa in carico medica
    IN_VISIT --> IN_TREATMENT : terapia avviata
    IN_VISIT --> WAITING_EXAMS : richiesta esami
    IN_TREATMENT --> WAITING_EXAMS : richiesta esami
    WAITING_EXAMS --> IN_VISIT : esiti disponibili
    WAITING_EXAMS --> IN_TREATMENT : esiti disponibili
    IN_VISIT --> WAITING_CONSULT : richiesta consulenza
    IN_TREATMENT --> WAITING_CONSULT : richiesta consulenza
    WAITING_CONSULT --> IN_VISIT : consulenza resa
    WAITING_CONSULT --> IN_TREATMENT : consulenza resa
    IN_TREATMENT --> IN_OBSERVATION : OBI
    IN_OBSERVATION --> IN_TREATMENT : fine OBI
    IN_OBSERVATION --> WAITING_ADMISSION : proposta ricovero
    TRIAGED --> WAITING_ADMISSION : ricovero diretto
    IN_VISIT --> WAITING_ADMISSION : boarding
    IN_TREATMENT --> WAITING_ADMISSION : boarding
    WAITING_ADMISSION --> ADMITTED : ricovero effettuato
    TRIAGED --> DISCHARGED : dimissione
    IN_VISIT --> DISCHARGED : dimissione
    IN_TREATMENT --> DISCHARGED : dimissione
    IN_OBSERVATION --> DISCHARGED : dimissione
    WAITING_EXAMS --> DISCHARGED : dimissione
    WAITING_CONSULT --> DISCHARGED : dimissione
    REGISTERED --> LEFT_BEFORE_VISIT : allontanamento
    WAITING_TRIAGE --> LEFT_BEFORE_VISIT : allontanamento
    TRIAGED --> LEFT_BEFORE_VISIT : allontanamento
    IN_VISIT --> LEFT_DURING_CARE : allontanamento
    IN_TREATMENT --> LEFT_DURING_CARE : allontanamento
    WAITING_EXAMS --> LEFT_DURING_CARE : allontanamento
    WAITING_CONSULT --> LEFT_DURING_CARE : allontanamento
    IN_OBSERVATION --> LEFT_DURING_CARE : allontanamento
    WAITING_ADMISSION --> LEFT_DURING_CARE : allontanamento
    REGISTERED --> REFUSED_CARE : rifiuto
    TRIAGED --> REFUSED_CARE : rifiuto
    IN_VISIT --> REFUSED_CARE : rifiuto
    IN_TREATMENT --> REFUSED_CARE : rifiuto
    WAITING_ADMISSION --> REFUSED_CARE : rifiuto
    IN_VISIT --> TRANSFERRED : trasferimento
    IN_TREATMENT --> TRANSFERRED : trasferimento
    IN_OBSERVATION --> TRANSFERRED : trasferimento
    WAITING_ADMISSION --> TRANSFERRED : trasferimento
    IN_VISIT --> DECEASED : decesso
    IN_TREATMENT --> DECEASED : decesso
    IN_OBSERVATION --> DECEASED : decesso
    WAITING_ADMISSION --> DECEASED : decesso
    DECEASED --> IN_TREATMENT : rettifica straordinaria
    LEFT_BEFORE_VISIT --> WAITING_TRIAGE : rettifica straordinaria
    ADMITTED --> [*]
    DISCHARGED --> [*]
    TRANSFERRED --> [*]
    LEFT_BEFORE_VISIT --> [*]
    LEFT_DURING_CARE --> [*]
    REFUSED_CARE --> [*]
    DECEASED --> [*]
```

> Nota Mermaid: le due riaperture da `DECEASED`/`LEFT_BEFORE_VISIT` sono disegnate per leggibilità
> ma sono **bloccate** nel codice senza `er.state.rectify` + motivazione + doppia approvazione.

### 2.2 Tabella delle transizioni

Legenda permessi: `PS_R` = `er.access.read`, `PS_W` = `er.access.update`,
`TRI` = `er.triage.create`, `MED` = `er.clinical.record`, `CLO` = `er.access.close`,
`ADM` = `adt.admission.create`, `RECT` = `er.state.rectify`.

| # | from | to | permesso | guard (`requires`) | effetti |
|---|------|----|----------|--------------------|---------|
| 1 | — | `REGISTERED` | `er.access.create` | paziente (reale o provvisorio), `arrival_mode`, `chief_complaint` | `registered_at`, `access_number`, evento `er.access.created`, stato paziente `IN_ER` |
| 2 | `REGISTERED` | `WAITING_TRIAGE` | `PS_W` | — | `triage_queue_at`, evento board |
| 3 | `WAITING_TRIAGE` | `TRIAGED` | `TRI` | `er_triage` con codice valido | `triaged_at`, `current_triage_code`, `wait_target_minutes` (fotografato), suggerimento+override tracciati, timer di rivalutazione |
| 4 | `TRIAGED` | `IN_VISIT` | `MED` | medico assegnato, codice colore presente | `visit_started_at`, `current_clinician_id`, stato paziente invariato (`IN_ER`) |
| 5 | `IN_VISIT` | `IN_TREATMENT` | `MED` | almeno una terapia/procedura registrata | evento `er.treatment.started` |
| 6 | `IN_VISIT`/`IN_TREATMENT` | `WAITING_EXAMS` | `MED` | almeno una `service_request` aperta | paziente `WAITING_EXAM`, timer esami |
| 7 | `WAITING_EXAMS` | `IN_VISIT`/`IN_TREATMENT` | `MED` | tutte le richieste dell'accesso con esito o annullate | stop timer esami, ritorno a `IN_ER` |
| 8 | `IN_VISIT`/`IN_TREATMENT` | `WAITING_CONSULT` | `MED` | consulenza richiesta (`er_consultation`) | — |
| 9 | `WAITING_CONSULT` | `IN_VISIT`/`IN_TREATMENT` | `MED` | consulenza con esito registrato | — |
| 10 | `IN_TREATMENT` | `IN_OBSERVATION` | `MED` | postazione OBI assegnata | `obi_started_at`, timer OBI (max configurabile, default 24 h) |
| 11 | `IN_OBSERVATION` | `IN_TREATMENT` | `MED` | — | chiusura OBI |
| 12 | `TRIAGED`/`IN_VISIT`/`IN_TREATMENT`/`IN_OBSERVATION` | `WAITING_ADMISSION` | `ADM` | proposta di ricovero con reparto richiesto | `boarding_started_at`, stato paziente `ADMITTED_PENDING`? **No**: resta `IN_ER` con flag boarding; evento `er.boarding.started` |
| 13 | `WAITING_ADMISSION` | `ADMITTED` | `ADM` + `CLO` | `admission` creata e letto assegnato | `closed_at`, stato paziente `ADMITTED`, evento `admission.created` |
| 14 | `TRIAGED`/`IN_VISIT`/`IN_TREATMENT`/`IN_OBSERVATION`/`WAITING_EXAMS`/`WAITING_CONSULT` | `DISCHARGED` | `CLO` | `er_closure` completa, verbale generato | `closed_at`, `er_closure.report_id`, ticket PS se dovuto, stato paziente `DISCHARGED` |
| 15 | `REGISTERED`/`WAITING_TRIAGE`/`TRIAGED` | `LEFT_BEFORE_VISIT` | `CLO` | motivo, verbale di allontanamento | `closed_at`, stato paziente `NONE`, documento obbligatorio |
| 16 | stati attivi di cura | `LEFT_DURING_CARE` | `CLO` | motivo, verbale, eventuale segnalazione | `closed_at`, stato paziente `NONE` |
| 17 | `REGISTERED`/`TRIAGED`/stati attivi | `REFUSED_CARE` | `CLO` | verbale di rifiuto firmato, oggetto del rifiuto | `closed_at`, stato paziente `NONE` |
| 18 | stati attivi | `TRANSFERRED` | `CLO` | struttura destinazione, verbale di trasferimento | `closed_at`, stato paziente `TRANSFERRED` |
| 19 | stati attivi | `DECEASED` | `MED` + `CLO` | constatazione di decesso, medico, data/ora | `closed_at`, stato paziente `DECEASED`, blocco totale |
| 20 | `DECEASED` | `IN_TREATMENT` | `RECT` + ruolo `medical_director`/`admin` | motivazione ≥ 50 caratteri, seconda approvazione, nota di rettifica | audit critico, `er.state_transitions.forced = true`, il verbale di decesso viene annullato con atto tracciato (non cancellato) |
| 21 | `LEFT_BEFORE_VISIT` | `WAITING_TRIAGE` | `RECT` | motivazione ≥ 20, rientro documentato | audit critico |
| 22 | `WAITING_ADMISSION` | `IN_TREATMENT` | `MED` | rinuncia al ricovero documentata | stop boarding |

### 2.3 Stati e semantica operativa

| Stato | Etichetta IT | Timer attivo | Note |
|-------|--------------|--------------|------|
| `REGISTERED` | Registrato | attesa triage | il cronometro "porta-triage" parte da `registered_at` |
| `WAITING_TRIAGE` | In attesa di triage | attesa triage | |
| `TRIAGED` | Triagiato / in attesa di visita | attesa visita (target per colore) | `overdue` quando `now - triaged_at > target_minutes` |
| `IN_VISIT` | In visita | durata visita | |
| `IN_TREATMENT` | In trattamento | durata trattamento | |
| `WAITING_EXAMS` | In attesa di esami | attesa esami | include laboratorio e radiologia |
| `WAITING_CONSULT` | In attesa di consulenza | attesa consulenza | |
| `IN_OBSERVATION` | In OBI | permanenza OBI | letto/postazione OBI obbligatorio |
| `WAITING_ADMISSION` | In attesa di ricovero (boarding) | boarding | soglia di allerta configurabile (default 2 h) |
| `ADMITTED` | Ricoverato | — | terminale per l'accesso PS (continua in ADT) |
| `TRANSFERRED` | Trasferito | — | terminale |
| `DISCHARGED` | Dimesso | — | terminale |
| `LEFT_BEFORE_VISIT` | Allontanato prima della visita | — | terminale, ma rettificabile |
| `LEFT_DURING_CARE` | Allontanato durante l'iter | — | terminale |
| `REFUSED_CARE` | Rifiuto di cure/ricovero | — | terminale |
| `DECEASED` | Deceduto | — | terminale, bloccato salvo rettifica straordinaria |

### 2.4 Rettifica (rilevante giuridicamente)

La rettifica **non** cancella nulla: crea una nuova transizione `forced`, una nota di rettifica
immutabile, un documento di annullamento collegato al verbale errato e un evento di audit critico
con doppia approvazione. La timeline dell'accesso mostra entrambe le versioni dei fatti.

---

## 3. Triage e ritriage

### 3.1 Codici colore e target (configurabili)

| Codice | Etichetta IT | Target attesa | Rivalutazione | Priorità | Resa accessibile |
|--------|--------------|---------------|---------------|----------|------------------|
| `RED` | Rosso — emergenza | 0 min (immediato) | 5 min | 1 | etichetta "Rosso", icona ⛔, bordo pieno |
| `ORANGE` | Arancione — urgenza indifferibile | 15 min | 15 min | 2 | etichetta, icona ▲, bordo tratteggiato |
| `BLUE` | Azzurro — urgenza differibile | 60 min | 30 min | 3 | etichetta, icona ■, bordo puntinato |
| `GREEN` | Verde — urgenza minore | 120 min | 60 min | 4 | etichetta, icona ●, bordo sottile |
| `WHITE` | Bianco — non urgenza | 240 min | 120 min | 5 | etichetta, icona ○, bordo grigio |

I target sono **fotografati** sul triage (`triages` e `er_accesses.wait_target_minutes`): cambiarli
in amministrazione non riscrive la storia né i tempi già misurati.

### 3.2 Suggerimento del codice (regole configurabili)

```
suggest(triage) -> { code, matched_rules[], score, explanations[] }
```

- Input: motivo di accesso (catalogo), parametri vitali, NRS, GCS, NEWS2, età, sesso, gravidanza,
  trauma, allergie note, percorsi attivi.
- Output: codice proposto + spiegazione delle regole attivate (mostrata all'infermiere).
- **Mai applicato automaticamente**: l'infermiere conferma o cambia. Se cambia, `override_reason`
  obbligatorio (≥ 10 caratteri, CHECK a DB) e il codice suggerito resta memorizzato.
- Regole ordinabili per priorità; una regola ha condizioni (`field op value`), codice risultante e
  motivazione localizzata. Set iniziale seed: NEWS2 ≥ 7 → Rosso; SpO2 < 90% → Arancione; PA sistolica
  < 90 → Arancione; dolore NRS ≥ 8 → Arancione; trauma maggiore → Rosso; etc. **Da validare
  clinicamente prima dell'uso.**
- Se nessuna regola si attiva: nessun suggerimento (`code_suggested = null`), decidesolo l'infermiere.

### 3.3 Ritriage

- Trigger: timer di rivalutazione scaduto, peggioramento clinico, richiesta del medico, attesa
  eccessiva (`overdue`), nuovo parametro vitale fuori soglia.
- Effetti: nuova riga `er_triages` (`sequence + 1`), aggiornamento `current_triage_code`,
  transizione di stato `TRIAGED → TRIAGED` registrata come retriage (non è un cambio di stato ma un
  evento storico), ricalcolo `wait_target_minutes` e `overdue`, evento board.
- Un ritriage **non** azzera il tempo di attesa già accumulato (si misura dall'accettazione); cambia
  solo il target applicabile da quel momento.

---

## 4. Stato generale del paziente

### 4.1 Stati

| `location_type` | Etichetta | Fonte |
|-----------------|-----------|-------|
| `NONE` | Non in struttura | chiusura accesso/visita, assenza di ricovero |
| `IN_ER` | In Pronto Soccorso | `er_accesses` aperto |
| `IN_OUTPATIENT` | In ambulatorio / visita | `opd_visits` in corso |
| `WAITING_EXAM` | In attesa di esame | richiesta aperta con paziente presente |
| `ADMITTED` | Ricoverato (reparto/letto) | `admissions` attivo + `bed_assignments` corrente |
| `IN_OPERATING_THEATRE` | In sala operatoria | `interventions` in corso |
| `IN_INTENSIVE_CARE` | In terapia intensiva | reparto con `kind = ICU` |
| `DISCHARGE_PENDING` | In dimissione | dimissione avviata, non chiusa |
| `DISCHARGED` | Dimesso | ultima dimissione |
| `TRANSFERRED` | Trasferito | trasferimento esterno |
| `DECEASED` | Deceduto | decesso registrato |

`clinical_condition`: `STABLE`, `OBSERVATION`, `CRITICAL` (separata dal luogo, con storico proprio).

### 4.2 Diagramma (derivato dagli eventi)

```mermaid
stateDiagram-v2
    [*] --> NONE
    NONE --> IN_ER : er.access.created
    IN_ER --> WAITING_EXAM : er.state.changed WAITING_EXAMS
    WAITING_EXAM --> IN_ER : esami completati
    IN_ER --> ADMITTED : admission.created
    IN_ER --> IN_OUTPATIENT : opd.visit.started
    IN_ER --> NONE : er.access.closed (dimissione/allontanamento/rifiuto)
    IN_ER --> TRANSFERRED : er.access.closed (trasferimento)
    IN_ER --> DECEASED : er.access.closed (decesso)
    IN_OUTPATIENT --> WAITING_EXAM : service.request.created
    IN_OUTPATIENT --> NONE : opd.visit.closed
    ADMITTED --> IN_OPERATING_THEATRE : intervention.started
    IN_OPERATING_THEATRE --> ADMITTED : intervention.finished
    ADMITTED --> IN_INTENSIVE_CARE : bed.assigned (reparto ICU)
    IN_INTENSIVE_CARE --> ADMITTED : transfer (reparto non ICU)
    ADMITTED --> DISCHARGE_PENDING : discharge.initiated
    DISCHARGE_PENDING --> ADMITTED : discharge.cancelled
    DISCHARGE_PENDING --> DISCHARGED : admission.discharged
    ADMITTED --> DECEASED : admission.discharged (decesso)
    ADMITTED --> TRANSFERRED : admission.transferred_out
    DISCHARGED --> NONE : nuova ammissione/accesso
```

### 4.3 Regole di derivazione (precedenza)

Quando più eventi sono compatibili, vince il più specifico:

```
DECEASED > TRANSFERRED > ADMITTED/IN_INTENSIVE_CARE/IN_OPERATING_THEATRE
        > WAITING_EXAM > IN_ER > IN_OUTPATIENT > DISCHARGE_PENDING > DISCHARGED > NONE
```

- Un solo record `patient_status` per paziente (`UNIQUE(patient_id)`); ogni cambiamento chiude la
  riga storica (`patient_status_history.to_at`) e ne apre una nuova.
- `patient_status_history` è append-only (trigger).
- Override manuale: permesso `patient.status.override`, motivo obbligatorio, `source_event =
  'manual_override'`; viene **corretto automaticamente** dal successivo evento di modulo (che
  riprende la derivazione) e l'override resta visibile in storico.
- Se un evento arriva fuori ordine (sincronizzazione offline), il service applica l'evento con il
  suo timestamp e ricalcola la catena in una transazione: la storia riflette l'ordine dei fatti, non
  quello di arrivo.

### 4.4 Banner di allerta (in ogni scheda paziente)

| Allerta | Fonte | Comportamento UI |
|---------|-------|------------------|
| Allergie | `patient_alerts(kind=ALLERGY)` | banner rosso persistente, non chiudibile |
| Isolamento infettivo | `patient_alerts(INFECTION_ISOLATION)` | banner arancione + icona |
| Rischio caduta | `patient_alerts(FALL_RISK)` | banner giallo + icona |
| DNR / direttive | `patient_alerts(DNR)` | banner blu scuro, testo "verificare direttive" |
| Identità non confermata | `patients.identity_confirmed = false` | banner grigio "identità provvisoria" |
| Gravidanza | `patient_alerts(PREGNANCY)` | banner lilla + indicazione settimana se nota |

Nessun colore da solo: ogni banner ha testo, icona e `role="status"`/`aria-live` appropriato.

---

## 5. Ciclo di vita del referto

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_VALIDATION : invio in validazione
    IN_VALIDATION --> DRAFT : restituito al redattore
    IN_VALIDATION --> VALIDATED : validazione clinica
    VALIDATED --> SIGNED : firma
    SIGNED --> RECTIFIED : addendum/rettifica
    RECTIFIED --> RECTIFIED : ulteriore addendum
    DRAFT --> CANCELLED : annullamento
    IN_VALIDATION --> CANCELLED : annullamento
    VALIDATED --> CANCELLED : annullamento motivato
    SIGNED --> [*]
    RECTIFIED --> [*]
    CANCELLED --> [*]
```

| Transizione | Permesso | Guard | Effetti |
|-------------|----------|-------|---------|
| `DRAFT → IN_VALIDATION` | `report.version.submit` | contenuto minimo per tipo, campi obbligatori del modello | `submitted_at` |
| `IN_VALIDATION → DRAFT` | `report.version.review` | motivazione | notifica all'autore |
| `IN_VALIDATION → VALIDATED` | `report.version.validate` | validatore ≠ autore (configurabile per tipologia) | `validated_at`, `validated_by` |
| `VALIDATED → SIGNED` | `report.version.sign` | firma del firmatario autorizzato, hash calcolato | `report_signatures`, hash, PDF artefatto immutabile, evento `report.signed` |
| `SIGNED → RECTIFIED` | `report.version.rectify` | motivazione ≥ 20, nuova versione con addendum | nuova `report_version` (`addendum_of_version_id`), la precedente resta firmata |
| `* → CANCELLED` | `report.version.cancel` | motivazione, mai su versione firmata senza permesso `report.version.cancel_signed` | documento di annullamento, audit critico |

Invarianti testati:

1. Una versione `SIGNED`/`RECTIFIED` non può cambiare `content`, `body_hash` né essere cancellata
   (trigger DB).
2. Non si firma senza `VALIDATED`.
3. Non si valida senza contenuto obbligatorio completo.
4. Ogni versione ha un hash verificabile e il PDF archiviato ha lo stesso hash del payload.
5. La catena versioni è monotona (`version_no`), senza buchi.

---

## 6. Altri cicli di vita

### 6.1 Ricovero (`admissions`)

```
PLANNED → ACTIVE → DISCHARGED
                  → DECEASED
                  → CANCELLED (solo prima della presa in carico)
ACTIVE  → ACTIVE  (trasferimento: nuova riga in transfers, stato invariato)
```

| Transizione | Permesso | Guard |
|-------------|----------|-------|
| `PLANNED → ACTIVE` | `adt.admission.create` | letto assegnato, medico responsabile |
| `ACTIVE → DISCHARGED` | `adt.admission.discharge` | tipo dimissione, diagnosi ICD, SDO compilata o marcata "da completare" |
| `ACTIVE → DECEASED` | `adt.admission.discharge` | constatazione, medico |
| `PLANNED → CANCELLED` | `adt.admission.cancel` | motivo |

Un ricovero dimesso non si riapre: un nuovo ricovero è un nuovo `admission` (e nuovo `encounter`).

### 6.2 Visita ambulatoriale (`opd_visits` / `appointments`)

```
Appointment: SCHEDULED → CHECKED_IN → IN_PROGRESS → COMPLETED
                        → CANCELLED
                        → NO_SHOW
```

`appointment.status` e `encounters.status` sono coerenti per costruzione (il service li muove
insieme); `NO_SHOW` dopo la tolleranza configurabile.

### 6.3 Documento clinico (`clinical_documents`)

`DRAFT → ISSUED → SIGNED → RECTIFIED`, con `CANCELLED` ammesso solo prima della firma (dopo: solo
annullamento motivato tracciato). Il protocollo viene assegnato all'emissione (`ISSUED`) e non
cambia più.

### 6.4 Richiesta di esame (`service_requests`)

```
REQUESTED → ACCEPTED → COLLECTED → IN_PROGRESS → RESULTED → VALIDATED → DELIVERED
REQUESTED/ACCEPTED/COLLECTED → CANCELLED (motivo)
```

Per PS: priorità derivata dal codice colore; le richieste `STAT` generano evidenza nel tabellone
laboratorio.

### 6.5 Farmaco controllato / kit di emergenza

`kit_check` registra completezza e discordanze; un kit incompleto crea `compliance_deadline` e un
alert in dashboard farmacia. Nessuna modifica automatica delle quantità: si registra un movimento.

---

## 7. Implementazione e test

```python
# domain/state_machine.py (estratto concettuale)
@dataclass(frozen=True)
class Transition:
    source: str
    target: str
    permission: str
    requires: tuple[str, ...] = ()
    forced: bool = False

class StateMachine:
    def available(self, state: str, perms: set[str]) -> list[Transition]: ...
    def check(self, state: str, target: str, perms: set[str], facts: Mapping[str, Any]) -> Transition: ...
```

Test obbligatori (Fase 4):

- ogni coppia (stato, stato) non elencata → `TransitionInvalid`;
- stato terminale senza permesso di rettifica → sempre rifiutato;
- transizione consentita ma guard non soddisfatta → `TransitionGuardFailed` con elenco dei campi
  mancanti;
- property-based: nessuna sequenza casuale di transizioni valide porta a uno stato senza uscita non
  terminale;
- integrazione: ogni transizione produce esattamente una riga storica e un evento audit;
- coerenza: `er_accesses.state` = ultima transizione, `closed_at` coerente con lo stato (CHECK DB).
