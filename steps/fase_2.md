# Fase 2 — Anagrafica pazienti, ricerca, fusione, configurazioni

Data: 2026-11-25
Stato: **completata** — 101 test verdi, lint pulito, migrazione `0002_patients`
reversibile, benchmark della ricerca entro il target su 500.000 anagrafiche,
flusso HTTP verificato sul server locale.

## 1. Cosa è stato costruito

### 1.1 Dominio puro (`opencare/domain/`)

| File | Contenuto |
|------|-----------|
| `enums.py` | Stati cartella, sesso, gruppi sanguigni, tipi di identificatore, allerte e severità, consensi, luoghi del paziente, condizioni cliniche; helper `sql_in()` per i CHECK SQLite |
| `patient.py` | Normalizzazione della chiave di ricerca (minuscolo, senza diacritici né apostrofi, spazi singoli), validazione del codice fiscale italiano con carattere di controllo e tolleranza all'omocodia, validazione STP/ENI/tessera/passaporto, formattazione di `CART-AAAA-NNNNNN` e `SCON-AAAA-NNNNNN`, età in anni, punteggio di somiglianza per i duplicati, blocchi di fusione |

Le regole sono senza I/O e testate senza database (`tests/test_patient_domain.py`).

### 1.2 Modelli e migrazione `0002_patients`

| Tabella | Contenuto |
|---------|-----------|
| `patients` | anagrafica, `search_normalized`, `aliases`, stato cartella, provvisorietà, identificatori cifrati con blind index, note cliniche cifrate, `merged_into_id`, `anonymized_at`, `version` |
| `patient_identifiers` | CF, tessera, STP, ENI, passaporto, altro; cifrati, unici per tipo tra le righe attive, soft void con motivo |
| `patient_alerts` | allergie, isolamento, rischio caduta, DNR, identità non confermata, gravidanza, anticoagulazione |
| `patient_consents` | consenso/revoca per tipo, versione, documento, note cifrate |
| `patient_next_of_kin` | contatti di riferimento, telefono cifrato |
| `patient_status` | proiezione corrente del luogo (una riga per paziente) |
| `patient_status_history` | storico append-only con chiusura dell'intervallo |
| `patient_merges` | fusione sorgente→target, punteggio, righe spostate, annullamento |
| `sequence_counters` | numerazione progressiva per ambito/anno (tabella tecnica) |
| `patient_fts` | tabella virtuale FTS5 trigram con `content='patients'` |

CHECK sui valori ammessi (`status`, `sex`, `blood_group`, `kind`, `severity`,
`location_type`, `clinical_condition`), `CHECK (status <> 'MERGED' OR
merged_into_id IS NOT NULL)`, unicità parziale del codice fiscale tra le
cartelle non fuse, trigger FTS (`patients_fts_ai/ad/au`) e trigger di
immutabilità dello storico stato.

### 1.3 Ricerca dietro interfaccia (ADR-19)

`opencare/search/patient_search.py` espone `PatientSearchBackend` e
`SqlitePatientSearchBackend`:

- FTS5 trigram su cognome/nome/alias, con `remove_diacritics 1`: `niccolo`
  trova `Niccolò`;
- blind index HMAC per la corrispondenza esatta su codice fiscale, tessera, STP
  ed ENI (i valori in chiaro non sono interrogabili);
- ricerca per prefisso su `search_normalized` quando il termine è più corto di
  tre caratteri (limite del tokenizer trigram);
- filtri `q`, `sex`, `birth_year`, `status`, `include_merged`, paginazione a
  cursore stabile (ordinamento per ULID decrescente).

### 1.4 API `/api/v1/patients`

| Metodo | Path | Permesso |
|--------|------|----------|
| GET | `/patients` | `patient.read` |
| POST | `/patients` (`force` per confermare i duplicati) | `patient.create` |
| POST | `/patients/provisional` | `patient.create_provisional` |
| GET | `/patients/duplicates` | `patient.merge.read` |
| POST | `/patients/merge/preview` | `patient.merge.read` |
| POST | `/patients/merge` | `patient.merge.execute` |
| POST | `/patients/merge/{id}/undo` | `patient.merge.execute` |
| GET | `/patients/{id}` | `patient.read` |
| PATCH | `/patients/{id}` (obbligatorio `If-Match`) | `patient.update` |
| POST | `/patients/{id}/confirm-identity` | `patient.identity.confirm` |
| POST/DELETE | `/patients/{id}/identifiers[/{iid}]` | `patient.update` |
| GET/POST | `/patients/{id}/alerts` | `patient.read` / `patient.alert.manage` |
| PATCH | `/patients/{id}/alerts/{aid}` | `patient.alert.manage` |
| GET/POST | `/patients/{id}/consents` | `patient.read` / `patient.consent.manage` |
| GET | `/patients/{id}/status`, `/status/history` | `patient.read` |
| PUT | `/patients/{id}/status` | `patient.status.override` |
| GET | `/patients/{id}/next-of-kin` | `patient.read` |
| POST | `/patients/{id}/gdpr/anonymize` | `gdpr.erase` |

Comportamenti trasversali: `ETag` su creazione, lettura e modifica; `If-Match`
obbligatorio sul `PATCH` (412 `patient.precondition_required` /
`patient.version_mismatch`); audit di creazione, modifica, lettura, ricerca,
fusione e anonimizzazione; errori `code + params` senza frasi.

### 1.5 Regole applicate

- **Duplicati:** somiglianza di nome, data di nascita e codice fiscale;
  oltre la soglia configurabile (default 60) la creazione risponde
  `409 patient.duplicate_suspected` con i candidati. `force=true` conferma, ma
  non consente due cartelle attive con lo stesso codice fiscale
  (`409 patient.identifier_taken`).
- **Paziente provvisorio:** `SCONOSCIUTO`, `is_provisional=true`, codice
  `SCON-AAAA-NNNNNN`; la conferma identità richiede nome e cognome reali,
  azzera la provvisorietà e conserva il codice provvisorio come traccia.
- **Identificatori:** cifrati, con blind index, unici per tipo; la rimozione è
  un soft void con motivo, mai una cancellazione fisica.
- **Allerte:** banner attivi/chiusi con motivo; lo stato è calcolato da
  `active_to`.
- **Consensi:** un consenso attivo per tipo; la revoca chiude quello attivo e
  resta tracciata; revoca senza consenso attivo → 409.
- **Stato:** override manuale con motivo ≥ 10 caratteri, storico append-only,
  chiusura dell'intervallo precedente.
- **Fusione:** sposta identificatori, allerte, consensi, contatti e stato sul
  target; gli identificatori duplicati restano sul sorgente come void motivati;
  il sorgente diventa `MERGED` con `merged_into_id`. Annullabile entro 7 giorni
  (configurabile) riportando indietro le righe registrate nella fusione.
- **Anonimizzazione GDPR:** svuota identificatori, contatti, note e data di
  nascita, chiude le allerte attive, azzera gli identificatori strutturati e
  imposta `ANONYMIZED`; numero cartella e storico restano (ADR-18).

## 2. Scelte prese e scostamenti documentati

1. **`sequence_counters`** (tabella tecnica non presente nell'ER): numeri di
   cartella e codici provvisori per anno, con `UPDATE … RETURNING` dentro
   `BEGIN IMMEDIATE`; nessun buco e nessuna corsa tra scrittori. La numerazione
   di protocollo della Fase 8 avrà la propria tabella `protocol_sequences`.
2. **`patients.aliases`**: colonna necessaria all'indice FTS (il modello citava
   gli alias solo dentro `search_normalized`).
3. **`patients.version`**: contatore per `ETag`/`If-Match`; l'ER non lo mostra
   ma il contratto API richiede la concorrenza ottimistica.
4. **`patients.allergies_enc`**: riepilogo libero delle allergie, distinto dalle
   allerte strutturate `patient_alerts` (che restano la fonte per i banner).
5. **`patient_status_history`**: append-only con **una sola** eccezione, la
   chiusura di `to_at` quando si apre la riga successiva. Il documento chiedeva
   sia la chiusura dell'intervallo sia il divieto di `UPDATE`: il trigger
   consente esclusivamente `NULL → valore` su `to_at`, rifiutando ogni altra
   modifica e la cancellazione.
6. **Fusione e dati liberi**: gli identificatori strutturati (righe) passano al
   target; telefono, email, indirizzo e allergie vengono copiati **solo se il
   target è vuoto** e l'elenco dei campi copiati è registrato, così l'annullamento
   li ripristina senza perdere modifiche successive.
7. **`break_glass_grants.patient_id` senza FK**: le concessioni della Fase 1
   possono riferirsi a ID non presenti nel database di sviluppo e il BTG nasce
   prima della cartella completa nel flusso PS. Il vincolo arriverà con la
   Fase 4 (controlli di esistenza e visibilità), come già annotato nel modello.
8. **Consensi**: `template_id`/`document_id` sono colonne senza FK finché i
   documenti non esistono (fasi 6–8).
9. **Audit delle ricerche**: si registra l'evento `patient.searched` senza il
   testo cercato, che sarebbe un dato personale ulteriore; le letture della
   scheda registrano `patient.viewed` con `patient_id`.
10. **Ricerca**: trigram con rimozione dei diacritici e apostrofi rimossi dalla
    chiave normalizzata (`D'Amico` = `Damico`); sotto i 3 caratteri si usa il
    prefisso su `search_normalized`. L'ordinamento per ULID decrescente rende il
    cursore stabile anche con risultati FTS.
11. **Soglia duplicati e finestra di annullamento** configurabili
    (`OPENCARE_PATIENT_DUPLICATE_SCORE_THRESHOLD=60`,
    `OPENCARE_PATIENT_MERGE_UNDO_DAYS=7`).
12. **Endpoint rinviati**: `/patients/{id}/timeline`, `/documents` ed
    `/exemptions` richiedono incontri, referti ed esenzioni (fasi 3, 6, 12) e
    non sono stati esposti a vuoto.

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest` (suite completa) | **101 passed** |
| `ruff check opencare tests migrations scripts` | **All checks passed** |
| Migrazione `head` → `base` → `head` | tabelle, FTS e trigger creati e rimossi; downgrade completo |
| FTS sincronizzato dopo INSERT/UPDATE | verificato dai test di ricerca |
| Benchmark 500.000 anagrafiche | **peggiore p95 196,5 ms** (target < 300 ms) |
| Avvio reale uvicorn su `127.0.0.1:8000` | health 200, rotte `/patients` presenti |
| Creazione reale con allerta | 201, `CART-2026-000001`, CF e telefono cifrati |
| Ricerca reale per nome parziale e CF | 200, entrambe trovano la cartella |
| Override stato reale | 200, `IN_ER` |
| Catena di audit dopo le operazioni | 11 eventi, `ok=true`, `head_matches=true` |

### 3.1 Benchmark (Windows, SQLite 3.49.1, 500.000 righe)

| Query | Hit | Mediana | p95 | Max |
|-------|-----|---------|-----|-----|
| `Rossi` (cognome comune) | 25 | 159,8 ms | 196,5 ms | 205,6 ms |
| `Rossi Mario` (cognome + nome) | 25 | 119,2 ms | 123,0 ms | 139,5 ms |
| `Ferr` (prefisso 4 caratteri) | 25 | 161,5 ms | 166,1 ms | 173,1 ms |
| `Giuseppe` (nome comune) | 25 | 134,6 ms | 139,2 ms | 165,7 ms |
| `ontan` (sottostringa interna) | 25 | 132,3 ms | 152,2 ms | 153,4 ms |

Caricamento: 500.000 anagrafiche in 18,8 s, ricostruzione FTS in 1,1 s.
Le misure sono della ricerca pura (backend), **senza** la scrittura di audit che
la API aggiunge a ogni lettura.

Riproduzione:

```bash
cd opencare-v2/backend
.venv/Scripts/python -m scripts.benchmark_patient_search --rows 500000 --repeats 20
```

## 4. Comandi utili

```bash
cd opencare-v2/backend
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m ruff check opencare tests migrations scripts

# sviluppo
cd ..
backend/.venv/Scripts/python -m opencare.cli init-db
backend/.venv/Scripts/python -m uvicorn opencare.main:app --app-dir backend \
  --host 127.0.0.1 --port 8000 --reload
```

Documentazione interattiva: <http://127.0.0.1:8000/api/v1/docs>.
Credenziali locali invariate: `admin` / `Direzione-2026!` (solo sviluppo,
`must_change_password=true`).

## 5. Limiti noti e prossimo passo

- Nessuna interfaccia web: la Fase 2 è solo backend, Swagger è la superficie di
  prova.
- Nessun endpoint di timeline/documenti/esenzioni (dipendono dalle fasi 3, 6, 12).
- `privacy.strict_mode` (cifratura dei nomi con rinuncia alla ricerca per
  sottostringa) non implementato: resta un'opzione di fase 14.
- Le notifiche di allerte e fusioni sono eventi di audit, non ancora messaggi ai
  reparti: manca il sottosistema notifiche.
- `break_glass_grants.patient_id` non ha ancora la FK (vedi §2.7).
- Il benchmark misura SQLite su un disco locale; con antivirus o dischi lenti i
  numeri possono peggiorare, il margine residuo sul target è di circa 100 ms.

**Fase 3 (prossima):** `0003_adt` — `encounters`, `admissions`, `bed_assignments`,
`transfers`, `diagnoses`, `interventions`, `clinical_notes` append-only,
`observations`; mappa letti coerente, ricovero da PS, dimissione con SDO draft.
