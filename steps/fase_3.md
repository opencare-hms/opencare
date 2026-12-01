# Fase 3 — ADT: reparti, letti, ricoveri, trasferimenti, dimissioni

Data: 2026-11-25
Stato: **completata** — 120 test verdi, lint pulito, migrazione
`0003_adt` reversibile, seed di stanze/letti e catalogo dimissioni, flusso HTTP
completo verificato sul server locale.

## 1. Cosa è stato costruito

### 1.1 Dominio puro (`opencare/domain/`)

| File | Contenuto |
|------|-----------|
| `enums.py` | Tipi e stati di incontro, tipi e sorgenti di ricovero, esiti e stati SDO, sistemi di codifica, tipi di diagnosi, esiti di intervento, tipi di nota, tipi e contesti di osservazione, turni, stati del letto |
| `adt.py` | NEWS2 con punteggio per parametro e allerta clinica (≥ 5 oppure un singolo parametro a 3), intervalli fisiologici ammessi, giorni di degenza per data di calendario, transizioni di ricovero/incontro, regole di disponibilità del letto, obbligo di diagnosi di dimissione, stato SDO per esito, normalizzazione ICD-10/ICD-9-CM, parsing di date e datetime |

Le regole sono senza I/O e testate senza database (`tests/test_adt_domain.py`).

### 1.2 Modelli e migrazione `0003_adt`

| Tabella | Contenuto |
|---------|-----------|
| `encounters` | perno dell'incontro (INPATIENT/ER/OUTPATIENT), reparto, clinico responsabile, apertura/chiusura, stato |
| `admissions` | estensione 1:1 del ricovero: tipo, sorgente, `er_access_id` (senza FK fino alla Fase 4), diagnosi di ingresso e dimissione cifrate, date, esito, tipo di dimissione, giorni di degenza, SDO, annullamento |
| `bed_assignments` | assegnazioni letto con intervallo; **indice unico parziale** su `bed_id` con `to_at IS NULL` |
| `transfers` | cambio reparto/letto con motivo, reparto e letto di origine/destino, approvazione |
| `discharge_types` | catalogo codificato delle modalità di dimissione con esito e codice SDO |
| `diagnoses` | diagnosi ICD-10/ICD-9-CM, tipo (primaria, secondaria, complicanza, comorbilità), descrizione cifrata |
| `interventions` | interventi con codice, nome cifrato, sala, chirurgo, esito, note cifrate |
| `clinical_notes` | diario clinico **append-only** (trigger `no_update`/`no_delete`), rettifica con `corrects_note_id`, ruolo dell'autore |
| `observations` | parametri vitali in JSON cifrato, NEWS2, GCS, dolore, anomalia |
| `nursing_handovers` | consegne per turno con bisogno assistenziale cifrato e ricevente |

La tabella `beds` è estesa con `block_reason`, `blocked_at`, `blocked_by` per il
blocco operativo (manutenzione, isolamento). Il trigger di immutabilità del diario
è installato sia dalla migrazione sia dalle fixture di test, così il vincolo vale
anche su SQL diretto.

### 1.3 Repository, service, API

| File | Contenuto |
|------|-----------|
| `repositories/adt.py` | query su letti e occupazione (join reparto→stanza→letto→assegnazione→ricovero→paziente), storico letto, ricoveri con filtri e cursore, assegnazioni, trasferimenti, diagnosi, interventi, diario, parametri, consegne |
| `services/adt.py` | mappa letti aggregata, blocco/sblocco, ricovero con assegnazione e proiezione `patient_status`, trasferimento, dimissione con LOS e SDO, annullamento entro finestra, diario/diagnosi/interventi/parametri/consegne, audit di ogni evento |
| `schemas/adt.py` | schemi di richiesta/risposta e convertitori; valori cifrati decifrati solo in uscita verso chi ha `adt.read` |
| `api/routers/adt.py` | 21 operazioni su 17 percorsi `/adt` (mappa, reparto, storico letto, blocco, ricoveri, trasferimento, dimissione e annullamento, diagnosi, interventi, diario, parametri, consegne, catalogo dimissioni) |
| `services/seed.py` | stanze e letti dimostrativi per reparto (2 letti per stanza, OBI in PS) e catalogo delle dimissioni, entrambi idempotenti |

Permessi aggiunti a RBAC: `adt.clinical.record` (medici) e `adt.nursing.record`
(infermieri). Catalogo ora a **94 permessi**; `readonly_auditor` continua a non
avere `adt.read`.

### 1.4 Regole applicate

- un solo ricovero attivo per paziente (`409 adt.patient_already_admitted`);
- un solo assegnatario per letto, garantito anche dall'indice unico parziale;
- letto occupato o bloccato rifiutato; il letto deve appartenere al reparto;
- `admission_type=FROM_ER` richiede `er_access_id` (422);
- trasferimento con motivo di almeno 10 caratteri e chiusura dell'assegnazione precedente;
- dimissione: diagnosi ICD obbligatoria per `HOME` e `VOLUNTARY`, SDO in bozza
  (`EXCLUDED` per decesso), letto liberato, incontro chiuso, stato paziente aggiornato
  (`DECEASED` per decesso);
- annullamento della dimissione entro `OPENCARE_ADT_DISCHARGE_CANCEL_MINUTES`
  (default 30), con riapertura del letto se ancora libero e traccia del motivo;
- diario, diagnosi, parametri e consegne non si aggiungono a un incontro chiuso
  (`409 adt.encounter_closed`); il diario non è modificabile né cancellabile;
- ogni scrittura e la lettura del dettaglio/diario finiscono nell'audit hash-chain.

## 2. Verifiche eseguite

```bash
cd opencare-v2/backend
.venv/Scripts/python -m pytest -q          # 120 passed
.venv/Scripts/python -m ruff check opencare tests migrations scripts
```

- `tests/test_adt_domain.py` (10 test): NEWS2 normale/patologico/ossigeno,
  intervalli, normalizzazione, LOS, transizioni, regole letto e dimissione, parsing.
- `tests/test_adt_api.py` (9 test): mappa con stanze/letti seed, ricovero con
  proiezione dello stato paziente e audit, conflitti (paziente già ricoverato,
  letto occupato, ricovero da PS senza accesso), diario con rettifica e blocco
  dell'UPDATE via trigger, parametri con NEWS2, diagnosi, consegne, trasferimento
  con storico letto, dimissione con obbligo diagnosi e annullamento, decesso,
  blocco/sblocco letto, permessi negati all'auditor.
- `tests/test_migrations.py`: upgrade→downgrade→upgrade verificato a mano su
  database temporaneo, con tabelle ADT e trigger `clinical_notes_no_update/no_delete`
  presenti dopo l'upgrade e assenti dopo il downgrade.
- Seed su database di sviluppo: 84 stanze, 168 letti, 5 tipi di dimissione.
- Smoke live su `127.0.0.1:8000`: login, mappa (8 reparti, MED 40 letti),
  creazione paziente `CART-2026-000002`, ricovero con letto, nota, parametri
  (NEWS2 1), diagnosi, dettaglio, dimissione (`DISCHARGED`, LOS 0, SDO `DRAFT`),
  letto tornato disponibile. Eventi `adt.*` presenti nell'audit e catena
  verificata con `verify-audit` (22 eventi, integra).

## 3. Scelte e ambiguità risolte

1. **Stato del ricovero derivato**, non memorizzato: `admitted_at`/`discharged_at`
   determinano `ACTIVE`/`DISCHARGED`, l'esito `DECEASED` determina lo stato mostrato
   `DECEASED`. Coerente con `docs/02-data-model.md` §5.
2. **`encounters.encounter_id` e `patient_status.encounter_id` senza FK**: come già
   per `break_glass_grants.patient_id`, il riferimento all'incontro resta senza
   vincolo finché la Fase 4 non introduce gli accessi PS; motivato in
   `docs/02-data-model.md`.
3. **Riapertura del letto all'annullamento**: l'assegnazione chiusa viene riaperta
   solo se il letto è ancora libero e non bloccato; altrimenti 409. Non si crea una
   seconda assegnazione, così l'indice unico parziale resta valido.
4. **Consegne infermieristiche** con permesso dedicato `adt.nursing.record`
   (medici e infermieri di reparto), mentre parametri e diario usano
   `adt.clinical.record`: il modello RBAC della Fase 1 non prevedeva i due codici,
   sono stati aggiunti e assegnati ai ruoli coerenti.
5. **`FROM_ER` senza accesso PS**: la Fase 4 non esiste ancora, quindi si accetta
   un `er_access_id` opaco (stringa) e lo si richiede obbligatoriamente; nessuna FK
   finché la tabella non esisterà.
6. **SDO**: alla dimissione nasce sempre in bozza; il decesso la segna `EXCLUDED`.
   La chiusura/trasmissione SDO appartiene a una fase successiva (flussi).
7. **Diario**: la rettifica è una nuova riga collegata, non una modifica; i trigger
   impediscono UPDATE/DELETE anche da SQL.
8. **Audit del diario**: la lettura dell'elenco note è auditata (`adt.notes_viewed`)
   perché il contenuto è clinico; le altre letture sono coperte da `adt.read` e dal
   dettaglio auditato.
9. **Errori di validazione dello schema**: seguono la convenzione già adottata dal
   progetto (HTTP 400 con `error.code`), mentre le violazioni di regola di dominio
   restituiscono 409/422 con codice specifico.

## 4. Limiti noti e passi successivi

- Nessun PDF di riepilogo di ricovero (`/adt/admissions/{id}/summary.pdf` resta in
  `docs/04-api.md` per la fase documentale).
- Nessuna gestione dei letti per sesso/isolamento oltre al flag `isolation_capable`
  e al blocco manuale; l'assegnazione non applica ancora regole di compatibilità.
- Il catalogo delle diagnosi/procedure non è popolato: si accetta codice e
  descrizione liberi, in attesa del catalogo codici (fase successiva).
- Le osservazioni non generano ancora avvisi/notifiche: NEWS2 è calcolato e
  memorizzato, l'allerta automatica arriverà con il modulo notifiche.
- Fase 4 (Pronto Soccorso) potrà collegare `er_access_id`, chiudere il cerchio
  PS→ricovero e usare `encounters` di tipo `ER`.
