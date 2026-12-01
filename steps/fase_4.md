# Fase 4 — Pronto Soccorso: accettazione, triage, percorsi, chiusura

Data: 2026-11-25
Stato: **completata** — 135 test verdi, lint pulito, migrazione `0004_er`
reversibile, triage con suggerimento a regole, percorso PS verificato sul server
locale (accettazione → triage → visita → trattamento → verbale di dimissione).

## 1. Cosa è stato costruito

### 1.1 Dominio puro (`opencare/domain/er.py`)

- macchina a stati completa di docs/03 §2 (16 stati, transizioni ammesse,
  terminali, rettifiche straordinarie con motivazione e permesso dedicato);
- permesso richiesto per **singola transizione** (non solo per endpoint):
  `er.access.update`, `er.triage.create`, `er.clinical.record`,
  `adt.admission.create`, `er.access.close`, `er.state.rectify`;
- motore di suggerimento del codice colore: regole ordinate per priorità,
  condizioni (`field op value` con `gte/gt/lte/lt/eq/neq/in`), primo match
  vincente, punteggio somma dei match ed elenco delle spiegazioni;
- validazione della deroga (motivo ≥ 10 caratteri quando il codice assegnato
  differisce dal suggerito), regole di chiusura per esito, ticket PS indicativo,
  calcolo attese/scadenze, livello di sovraffollamento.

Il suggerimento **non viene mai applicato automaticamente**: se l'infermiere non
indica un codice si usa quello proposto; se lo cambia deve motivarlo e il
suggerimento resta memorizzato nella riga di triage.

### 1.2 Modelli e migrazione `0004_er`

| Tabella | Contenuto |
|---------|-----------|
| `er_accesses` | estensione 1:1 dell'incontro ER: numero `PS-AAAA-NNNNNN`, modalità di arrivo, motivo cifrato, stato, codice colore corrente, sala e medico correnti, reparto proposto per il ricovero, tempi, `state_version`, chiave di idempotenza |
| `er_triages` | triage e ritriage **immutabili** con `sequence`, codice assegnato/suggerito, motivo della deroga, parametri vitali, NEWS2, gravidanza, trauma, allergie e note cifrate, percorso rapido |
| `er_state_transitions` | storia append-only con stato di origine (nullo alla creazione), motivo, attore, durata, flag `forced` |
| `er_assignments` | sala/medico con intervallo e **indice unico parziale** sull'assegnazione aperta |
| `er_notes` | diario PS append-only con rettifica collegata (`corrects_note_id`) |
| `er_consultations` | richiesta consulenza e risposta (`REQUESTED`/`ANSWERED`) |
| `er_procedures` | procedure eseguite in PS |
| `er_medication_admins` | terapie somministrate, append-only |
| `er_family_communications` | comunicazioni ai familiari |
| `er_closures` | verbale di chiusura: esito, anamnesi, obiettività, diagnosi ICD, terapia, prognosi, istruzioni, follow-up, destinazione, ticket |
| `triage_codes` | codici colore con colore, icona, target, rivalutazione, priorità |
| `triage_rules` | regole del motore di suggerimento (condizioni JSON, codice, punteggio, spiegazione) |
| `fast_tracks` | percorsi rapidi con reparto e target |

Trigger append-only: `er_notes`, `er_medication_admins`, `er_triages`,
`er_state_transitions` (UPDATE e DELETE bloccati anche da SQL diretto).
Il CHECK su `sequence_counters.scope` è esteso con `ER_ACCESS`.

### 1.3 Service, API e integrazione

| File | Contenuto |
|------|-----------|
| `repositories/er.py` | query tabellone/registro con join su paziente, codice, sala, esito; storico stati e triage; assegnazioni; cartella; catalogo triage |
| `services/er.py` | accettazione idempotente, anonima con cartella provvisoria, triage/ritriage, transizioni con guardie, assegnazione sala, diario/diagnostica/terapia/consulenze/comunicazioni, verbale di chiusura, tabellone, metriche, sovraffollamento, registro ed export CSV, proiezione `patient_status`, audit |
| `schemas/er.py` | richieste/risposte e convertitori |
| `api/routers/er.py` | 32 operazioni su 27 percorsi `/er` |
| `services/seed.py` | 5 codici colore, 6 regole di suggerimento, 2 percorsi rapidi, 5 sale PS (OBI, 3 box, isolamento) |
| `services/adt.py` | un ricovero `FROM_ER` ora valida che l'accesso PS esista, sia dello stesso paziente e non chiuso |

Guardie applicate:

- triage solo da `WAITING_TRIAGE`; ritriage solo dopo un triage e su accesso aperto;
- `IN_VISIT` richiede codice colore e assegna il medico; `IN_TREATMENT` da
  `IN_VISIT` richiede almeno una terapia o procedura;
- `WAITING_CONSULT` richiede una consulenza richiesta; il ritorno a
  visita/trattamento richiede che tutte le consulenze abbiano esito;
- `IN_OBSERVATION` richiede una sala di tipo `OBI`;
- `WAITING_ADMISSION` richiede il reparto proposto; `ADMITTED` richiede un
  ricovero ADT collegato allo stesso accesso;
- le chiusure passano solo dal verbale (`/closure`), non dalle transizioni;
- rettifica di `DECEASED`/`LEFT_BEFORE_VISIT` con `er.state.rectify`, motivo
  lungo e transizione `forced`; il verbale resta nello storico.

### 1.4 Statistiche

- tabellone: attese porta-triage, attesa visita con scadenza rispetto al target,
  permanenza, boarding, occupazione sale per colore;
- metriche: conteggi, abbandoni e tasso, media/mediana/massimo di porta-triage,
  triage-visita e permanenza, mix colori;
- sovraffollamento: capienza sale PS, occupazione, boarding, rossi, livello
  (`NORMAL`/`BUSY`/`OVERLOADED`) e reparti con boarding;
- registro PS filtrabile per periodo ed export CSV (`;`, UTF-8).

## 2. Verifiche eseguite

```bash
cd opencare-v2/backend
.venv/Scripts/python -m pytest -q          # 135 passed
.venv/Scripts/python -m ruff check opencare tests migrations scripts
```

- `tests/test_er_domain.py` (7 test): transizioni valide/invalide, permessi per
  transizione, rettifiche con motivazione, motore di suggerimento e priorità,
  deroga obbligatoria, regole di chiusura, tempi/scadenze/ticket, sovraffollamento.
- `tests/test_er_api.py` (8 test): numerazione e idempotenza, accesso anonimo con
  cartella provvisoria, suggerimento + triage + ritriage + tabellone, percorso
  completo fino alla dimissione (guardie consulenza e terapia incluse), diario
  append-only, boarding → ricovero ADT → stato `ADMITTED`, metriche/registro/CSV,
  permessi negati all'auditor.
- `tests/test_migrations.py`: upgrade→downgrade→upgrade verificato, tabelle ER e
  trigger immutabili presenti, assenti dopo il downgrade.
- Seed su database di sviluppo: 5 codici, 6 regole, 2 percorsi rapidi, 5 sale PS.
- Smoke live su `127.0.0.1:8000`: accesso `PS-2026-000001`, suggerimento `RED`
  con `news2_critico` + `ipoossia`, triage NEWS2 7, tabellone con 1 rosso,
  visita/nota/ECG/trattamento, verbale `DISCHARGED` senza ticket, metriche e
  export CSV (2 righe).

## 3. Scelte e ambiguità risolte

1. **Paziente minimo all'accettazione**: `/er/accesses` accetta `patient_id`
   oppure dati anagrafici minimi (crea la cartella con la logica della Fase 2);
   `/er/accesses/anonymous` crea sempre una cartella provvisoria `SCON-`.
2. **Permessi per transizione**: il router richiede `er.access.read` come
   permesso di ingresso, poi il service verifica il permesso specifico della
   transizione con i permessi reali dell'utente (`Authentication.permissions`).
   È stato aggiunto `er.state.rectify` (catalogo a 95 permessi), assegnato al
   direttore sanitario e all'amministratore.
3. **Esami senza modulo richieste**: `service_requests` appartiene alla fase di
   laboratorio/diagnostica; la transizione a `WAITING_EXAMS` richiede quindi un
   motivo (≥ 5 caratteri) e la guardia "richiesta aperta" sarà attivata quando
   il modulo esisterà. Limite dichiarato, nessun dato finto.
4. **Chiusura unica**: le transizioni terminali cliniche passano dal verbale
   `/closure`; `/transitions` risponde `409 er.use_closure_endpoint`, evitando
   stati terminali senza verbale.
5. **Rettifica**: riapre l'accesso (`closed_at` azzerato) e conserva il verbale
   precedente nello storico; l'audit registra `er.state_rectified` con flag
   `forced` sulla transizione. L'annullamento formale del verbale sarà nella
   fase documentale.
6. **Ticket PS**: regola indicativa (esente per `RED`/`ORANGE` o su richiesta
   esplicita); le regole di esenzione complete sono configurazione della fase
   amministrativa.
7. **`current_room_id` e sale PS**: le sale PS usano `rooms` del reparto con
   `is_er=1` (tipi `BOX`, `OBI`, `ISOLATION`), evita una tabella duplicata.
8. **Suggerimento senza regole attive**: nessun codice proposto; l'infermiere
   deve sceglierlo esplicitamente.

## 4. Limiti noti e passi successivi

- Non implementati in questa fase (presenti in docs/04 §5 come obiettivi di
  fase): stream SSE `/er/stream`, timeline PDF, sincronizzazione offline
  (`/er/emergency-batch`, `/er/offline/conflicts`), CRUD amministrativo di
  codici/regole/percorsi/sale e controlli kit di emergenza. Nessun segnaposto:
  le rotte non esistono finché non saranno realizzate.
- Le richieste di esami non sono collegate: la guardia su `WAITING_EXAMS` è
  sostituita dalla motivazione finché non arriva `service_requests`.
- Il verbale non genera ancora un documento firmato: la refertazione è la fase
  successiva (Fase 5), che collegherà `er_closures.report_id`.
- Il ticket non produce una pratica di cassa: la contabilità arriva più avanti.
- Le sale PS non hanno regole automatiche di assegnazione per codice/isolamento.
