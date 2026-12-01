# OpenCare — Architettura (Fase 0)

> Documento di riferimento per tutte le fasi successive.
> Versione: 1.0 — Fase 0.

## 1. Obiettivo e ambito

OpenCare è un gestionale ospedaliero per piccoli e medi presidi (30–300 posti letto), pensato per
contesti a connettività scarsa o assente, con un Pronto Soccorso completo (accettazione, triage a 5
codici, macchina a stati, diario, tabellone, verbali). Copre il ciclo clinico e amministrativo:
anagrafica, ADT, PS, ambulatorio, refertazione, modulistica, burocrazia, laboratorio,
farmacia/magazzino, materno-infantile, fatturazione, statistiche, amministrazione.

OpenCare è **software di supporto**. Non automatizza decisioni cliniche: suggerisce (es. codice di
triage), non decide; ogni suggerimento è confermato o corretto da un operatore identificato e
tracciato. Prima di un uso reale servono validazione clinica, valutazione di sicurezza e conformità
normativa (vedi §13).

## 2. Principi di progettazione

| # | Principio | Conseguenza tecnica |
|---|-----------|---------------------|
| P1 | **La storia clinica non si riscrive** | Referti, verbali, diario e audit log sono append-only, imposti da trigger SQLite oltre che dal service layer. Correzioni = nuova versione / nota di rettifica. |
| P2 | **L'operatore è sempre identificato** | Nessuna azione clinica senza `actor_id`; audit con hash chain; firme con metodo dichiarato. |
| P3 | **Degrado graceful, mai perdita di dati** | Funziona su LAN senza internet; PWA con cache in sola lettura; modalità emergenza PS con outbox IndexedDB e sincronizzazione idempotente. |
| P4 | **Minimizzazione e cifratura dei dati sensibili** | Cifratura a riposo per campi sanitari (AES-256-GCM), tier documentato in §10. |
| P5 | **Regole di dominio pure e testabili** | Macchine a stati, regole di triage, NEWS2, GCS vivono in `domain/` senza I/O: unit test puri, property-based dove serve. |
| P6 | **Il colore non è mai l'unica informazione** | Codici triage sempre resi con etichetta + icona + pattern (WCAG 2.1 AA). |
| P7 | **Una sola verità per il "dov'è il paziente"** | `patient_status` derivato da eventi di modulo, con un solo luogo corrente e storico completo. |
| P8 | **Semplicità operativa** | Un solo processo applicativo, un solo file di database, backup con `VACUUM INTO`, nessun Docker, nessun servizio esterno obbligatorio. |

## 3. Architettura logica

```mermaid
flowchart LR
    subgraph Client["Client (LAN / tablet PS)"]
        SPA["React PWA<br/>Vite + TS"]
        SW["Service Worker<br/>cache shell + IndexedDB outbox"]
    end

    subgraph Edge["Reverse proxy (Caddy/nginx, locale)"]
        TLS["TLS + compressione<br/>rate limit per IP"]
    end

    subgraph App["OpenCare backend (uvicorn, 1 worker)"]
        API["FastAPI /api/v1<br/>router → service → repository"]
        DOM["domain/<br/>state machine, triage, NEWS2, GCS"]
        BUS["Event bus in-process<br/>+ outbox_event"]
        SSE["SSE /er/stream<br/>tabellone realtime"]
        PDF["Renderer Jinja2 → PDF"]
        AUD["Audit hash-chain<br/>break-the-glass"]
    end

    subgraph Data["Persistenza locale"]
        DB[("SQLite (WAL)<br/>opencare.db")]
        FTS[("FTS5 patient search")]
        FS["Storage file<br/>referti, allegati, PDF firmati"]
        BK["Backup cifrati<br/>VACUUM INTO + age/gpg"]
    end

    SPA -->|HTTPS REST| TLS
    SW -.->|outbox offline| TLS
    TLS --> API
    API --> DOM
    API --> DB
    API --> FTS
    API --> FS
    API --> BUS
    BUS --> SSE
    SSE --> SPA
    API --> PDF
    API --> AUD
    DB --> BK
    FS --> BK
```

### 3.1 Strati del backend (regole di dipendenza)

```
router  →  service  →  repository  →  models/SQLAlchemy
             ↓
          domain (puro, senza I/O)
```

- **router**: solo HTTP — parsing, validazione Pydantic, dependency di autenticazione, mapping
  errori→status code. Nessuna query, nessuna regola.
- **service**: transazione, controllo permessi, orchestrazione, emissione eventi, audit. È l'unico
  strato che può aprire/chiudere una `UnitOfWork`.
- **repository**: query SQLAlchemy, nessuna decisione di business, nessun `commit`.
- **domain**: funzioni pure e macchine a stati. Vietato importare `sqlalchemy`, `fastapi`, `httpx`.
- **schemas**: Pydantic v2 (`model_config = ConfigDict(from_attributes=True)`), separati per
  input/output; mai esporre gli ORM.

Un test di architettura (`tests/unit/test_layering.py`) verifica gli import vietati per strato.

### 3.2 Moduli funzionali (package `opencare/modules/<nome>`)

Ogni modulo espone: `router.py`, `service.py`, `repository.py`, `models.py`, `schemas.py`.
I moduli comunicano tramite `service` pubblici o eventi di dominio, **mai** importando repository
altrui.

`auth`, `patients`, `adt`, `er`, `reports`, `documents`, `bureaucracy`, `patient_status`, `opd`,
`lab`, `pharmacy`, `maternal`, `billing`, `stats`, `admin`.

## 4. Frontend

| Aspetto | Scelta |
|---------|--------|
| Build | Vite 6 + React 18/19, TypeScript `strict` |
| Stato server | TanStack Query (cache, retry, invalidazione su eventi SSE) |
| Routing | React Router (route per modulo, lazy) |
| UI | CSS Modules + design token; primitive accessibili (Radix) per dialog/tabs/select |
| Form | React Hook Form + Zod (stessi vincoli dei Pydantic, tradotti) |
| i18n | `react-i18next`, JSON per lingua, default `it`, fallback `en`; nessuna stringa hardcoded |
| Realtime | `EventSource` su `/api/v1/er/stream`, riconnessione con `Last-Event-ID` |
| Offline | Service Worker custom (`sw.ts`), IndexedDB (idb) per outbox e cache di consultazione |
| Triage tablet | layout a due colonne, target ≥ 44px, tastiera numerica, nessun drag-only |
| Test | Vitest + Testing Library; Playwright per i flussi critici |

### 4.1 Struttura feature

```
src/features/<dominio>/
  api.ts        # chiamate tipizzate
  hooks.ts      # useQuery/useMutation
  components/   # UI del dominio
  pages/        # route-level
  schemas.ts    # zod
```

## 5. Realtime

- **SSE** per il tabellone PS e le code (`/api/v1/er/stream?board=...`), eventi tipizzati
  (`er.access.created`, `er.triage.assigned`, `er.state.changed`, `er.board.overcrowding`,
  `bed.assigned`, `report.signed`, `patient.status.changed`).
- Implementazione: bus pub/sub in-process (`core/events/bus.py`) alimentato **dopo il commit**
  (`after_commit` hook), con persistenza degli eventi in `outbox_event` (retention 24 h) per il
  replay tramite `Last-Event-ID`.
- Perché SSE e non WebSocket: il tabellone è un flusso unidirezionale server→client, SSE è più
  semplice da proxare, riconnette da solo e non richiede handshake custom. Le azioni restano REST.
  Un canale WebSocket bidirezionale è previsto solo se in futuro servirà collaborazione in tempo
  reale su testi (non in Fase 0–14).
- Il processo è **single-worker** (vedi §8): il bus in-process è quindi coerente. La scalabilità
  multi-processo è documentata come percorso Postgres + `LISTEN/NOTIFY` (§8.4), non implementata.

## 6. Modalità resiliente e offline

| Livello | Comportamento |
|---------|---------------|
| LAN senza internet | Tutto funziona: nessuna CDN, font self-hosted, nessuna chiamata esterna. |
| Backend irraggiungibile dal client | PWA mostra dati in cache (sola lettura) e, in **modalità emergenza PS**, consente la registrazione di un accesso con dataset minimo. |
| Sincronizzazione | `POST /api/v1/er/emergency-batch` con `Idempotency-Key` e UUID generati dal client; il server marca `source=offline`, conserva `client_created_at` e `synced_at`, e mette in evidenza le incongruenze (es. paziente creato due volte). |
| Conflitti | Nessun merge automatico di dati clinici: i duplicati finiscono in una coda "Da verificare" (vedi §6.1). |

### 6.1 Dataset minimo offline (deliberatamente ridotto)

Solo: identificativo provvisorio, sesso, età apparente, motivo di accesso, modalità di arrivo,
parametri vitali di triage, codice colore assegnato, operatore, timestamp locale. Niente referti,
niente anagrafica completa, niente farmaci. Il resto si completa dopo la sincronizzazione, che
avviene **prima** di qualunque consultazione del paziente nell'applicazione.

### 6.2 Garanzie del client offline

- Cifratura locale del DB IndexedDB tramite WebCrypto con chiave derivata da PIN di reparto?
  **No**: la chiave resterebbe sul dispositivo. Scelta: l'outbox contiene solo il dataset minimo
  (§6.1), ha TTL di 72 h, viene svuotato alla sincronizzazione e il dispositivo deve essere un
  tablet aziendale con blocco schermo. Motivazione e limite sono esplicitati nel manuale.

## 7. Modello di dominio: `encounter` come perno

Un solo concetto unifica PS, ambulatorio, ricovero:

```
encounter (1) ─── (0..1) er_access        type = ER
              ├── (0..1) admission       type = INPATIENT | DAY_HOSPITAL
              └── (0..1) opd_visit       type = OUTPATIENT
```

Conseguenze: una sola timeline del paziente, un solo motore di refertazione, un solo conto
economico (`charge`) agganciabile a qualunque encounter, e lo stato generale (§9) derivabile da un
unico identificatore di contesto.

## 8. Persistenza e SQLite

### 8.1 PRAGMA di avvio (applicati a ogni connessione)

```sql
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;
PRAGMA busy_timeout=5000;
PRAGMA temp_store=MEMORY;
PRAGMA cache_size=-64000;      -- ~64 MB
PRAGMA mmap_size=268435456;    -- 256 MB
PRAGMA wal_autocheckpoint=1000;
```

### 8.2 Scritture

- Transazioni di scrittura con `BEGIN IMMEDIATE` per evitare upgrade di lock e `SQLITE_BUSY`
  tardivi; un `asyncio.Lock` serializza i batch di scrittura pesanti (es. import massivi).
- Nessuna scrittura dentro una transazione di lettura lunga (paginazione con cursor, non con
  `OFFSET` su tabelle grandi).

### 8.3 Perché SQLite (e quando non basta)

Pro: un solo file da backuppare, zero amministrazione, prestazioni eccellenti per un presidio con
decine di postazioni, WAL con lettori concorrenti. Contro: un solo writer, nessuna replica nativa.
Per OpenCare (30–300 posti letto, < 80 postazioni concorrenti, carico a raffica) è adeguato.
Il layer repository evita SQL specifico tranne la ricerca full-text, isolata dietro
`PatientSearchBackend` (§8.4) così la migrazione a PostgreSQL è un lavoro circoscritto.

### 8.4 Percorso di crescita (documentato, non implementato)

1. `PatientSearchBackend` con implementazione Postgres (`pg_trgm`) al posto di FTS5.
2. Bus eventi su `LISTEN/NOTIFY` + più worker uvicorn (o gunicorn+uvicorn).
3. Backup con `pg_basebackup`/WAL archiving; cifratura a riposo a livello di volume.

### 8.5 Migrazioni

Alembic con `render_as_batch=True` (SQLite non supporta `ALTER COLUMN`). Ogni migrazione che tocca
tabelle cliniche crea/ripristina i trigger di immutabilità (`db/triggers.py`), e un test verifica che
nessun trigger sia mancante dopo `upgrade head`.

## 9. Stato generale del paziente

`patient_status` è **derivato**, non inserito a mano dal chiamante generico:

| Evento sorgente | Transizione di stato |
|-----------------|----------------------|
| `er.access.created` | `IN_ER` |
| `er.state.changed → IN_EXAM` | `WAITING_EXAM` (con `context_encounter`) |
| `er.state.changed → ADMITTED` / `admission.created` | `ADMITTED` + reparto/letto |
| `bed.assigned` | `ADMITTED` aggiorna letto |
| `admission.transferred` (-> reparto) | `ADMITTED`, nuovo reparto |
| `admission.discharged` | `DISCHARGED` (o `DECEASED`) |
| `opd.visit.started` | `IN_OUTPATIENT` |
| `report.signed` con `imaging` | `WAITING_EXAM` finché l'incontro è aperto |
| override manuale autorizzato | `MANUAL_OVERRIDE` (permesso dedicato, motivo obbligatorio) |

Regole: un solo `location` corrente; ogni cambiamento scrive `patient_status_history`; la
condizione clinica (`STABLE | OBSERVATION | CRITICAL`) è gestita separatamente con storico;
`IDENTITY_UNCONFIRMED` è un alert, non uno stato. Dettaglio in `03-state-machines.md`.

## 10. Sicurezza e GDPR

### 10.1 Classificazione dei dati e cifratura a riposo

SQLite non ha TDE: la cifratura è **a livello di colonna**, AES-256-GCM, chiave derivata con
HKDF-SHA256 dalla master key (`OPENCARE_MASTER_KEY`, 32 byte, da file con permessi ristretti o
variabile d'ambiente). Payload: `v1:<base64(nonce||ciphertext||tag)>`, AAD = `tabella.colonna`.

| Tier | Contenuto | Trattamento |
|------|-----------|-------------|
| T0 | Configurazione, cataloghi (ICD, esami, farmaci), reparti | In chiaro |
| T1 | **Dati sanitari**: diario, parametri, diagnosi, terapie, referti, allergie, note, esiti, verbali | Cifrati (colonna) |
| T2 | Anagrafica: nome, cognome, data di nascita, sesso | In chiaro **per poter cercare** (default); in `privacy.strict_mode` cifrati |
| T3 | Identificatori e contatti: CF, STP/ENI, tessera, telefono, email, indirizzo | Cifrati + **blind index** HMAC-SHA256 per ricerca esatta |

Motivazione del compromesso su T2: la ricerca "< 300 ms su 500.000 anagrafiche" richiede un indice
navigabile sui nomi. I nomi non sono dati di categoria particolare; il rischio residuo è accettato e
documentato, e `privacy.strict_mode` (cifratura T2 + ricerca solo per blind index) è la modalità per
chi non accetta il compromesso — con la perdita della ricerca per sottostringa.

Blind index: `HMAC-SHA256(key_search, normalize(value))`, `key_search` derivata separatamente dalla
master key. Consente uguaglianza (CF, tessera) ma non range/ordine: sufficiente per il caso d'uso.

### 10.2 Audit log

Tabella append-only `audit_log` con catena di hash:

```
hash_n = SHA256( hash_{n-1} || canonical_json(evento) )
```

Campi: `id`, `occurred_at`, `actor_id`, `actor_role`, `action`, `entity`, `entity_id`,
`patient_id` (quando applicabile), `ip`, `user_agent`, `request_id`, `reason`,
`break_glass_grant_id`, `before_hash`, `after_hash`, `prev_hash`, `hash`.

- Si registrano **letture** di dati clinici (non solo scritture): minimizzazione = registrare
  l'accesso, non duplicare il contenuto.
- Trigger `BEFORE UPDATE/DELETE` con `RAISE(ABORT)`.
- Verifica integrità: `GET /api/v1/admin/audit/verify` ricalcola la catena e riporta il primo
  punto di rottura.
- Retention configurabile (default 10 anni, non inferiore ai termini di legge applicabili);
  nessuna cancellazione automatica senza regola esplicita e tracciata.

### 10.3 Autenticazione, sessioni, RBAC

- Password: **Argon2id** (parametri OWASP: m=19 MiB, t=2, p=1 minimo, calibrati in Fase 1).
- Access token JWT (HS256 con chiave dedicata, 15 min, claim: `sub`, `roles`, `perms_hash`,
  `sid`, `exp`, `iat`, `jti`). Refresh token opaco (random 256 bit), salvato **hash** in
  `user_session`, rotazione a ogni uso con rilevamento di riuso (revoca dell'intera famiglia).
- Il refresh token viaggia in cookie `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth`, l'access
  token resta in memoria nel client (mai `localStorage`). CSRF: header `X-CSRF-Token` con
  double-submit sul solo endpoint di refresh; tutte le mutazioni richiedono `Bearer` + controllo
  `Origin` (`isSameOrigin`).
- Rate limiting: per IP e per utente su login (5 tentativi/5 min, blocco progressivo), refresh e
  endpoint costosi; implementazione con middleware + tabella `rate_limit_bucket` (nessun Redis).
- RBAC a permessi granulari: stringhe `dominio.risorsa.azione` (es. `er.triage.create`,
  `report.version.sign`, `patient.merge.execute`, `admin.audit.read`). Ruoli = insiemi di permessi;
  ruoli di sistema non modificabili nei permessi base ma clonabili.

### 10.4 Break-the-glass

1. L'utente apre la scheda protetta senza permesso ordinario → 403 con codice `AUTH_BTG_REQUIRED`.
2. `POST /api/v1/auth/break-glass` con `patient_id`, `reason` (min 30 caratteri), `scope`,
   `duration_minutes` (max 60).
3. Il server crea `break_glass_grant` (utente, paziente, motivo, scadenza, ip) e notifica i
   responsabili (`audit` + evento `security.btg.used` in dashboard direzione).
4. Durante la finestra l'accesso è consentito solo a quel paziente; ogni lettura è marcata
   `break_glass=true` nell'audit con `reason`.
5. Revoca manuale e scadenza automatica; report periodico obbligatorio in UI (`/admin/security/btg`).

### 10.5 Diritto all'oblio e conservazione

- Anonimizzazione (`POST /patients/{id}/gdpr/anonymize`): sostituzione di T2/T3 con valori
  sintetici, rimozione allegati identificativi, mantenimento dei dati clinici aggregati dove la
  legge lo consente (documenti sanitari hanno termini di conservazione propri).
- Blocco: se esistono documenti firmati soggetti a conservazione obbligatoria, l'operazione
  richiede permesso `gdpr.erase.override`, produce un atto motivato e non elimina quei documenti.
- Nessuna `DELETE` fisica su tabelle cliniche: lo stato diventa `ANONYMIZED`/`VOID` con storico.

## 11. Immutabilità documentale

| Oggetto | Regola | Applicazione |
|---------|--------|--------------|
| `report_version` | Ogni modifica = nuova riga; `status` in (`VALIDATED`,`SIGNED`,`RECTIFIED`) non aggiornabile | trigger + service |
| `er_note`, `clinical_note` | Nessun update/delete; rettifica = nuova nota con `corrects_note_id` | trigger |
| `clinical_document_version` | Idem referti | trigger |
| `audit_log` | Append-only | trigger |
| `report_signature`, `document_signature` | Append-only | trigger |

Firma: `signature_method` (`SIMPLE`, `OTP`, `FEA_PLUGIN`), `signed_at` (server, UTC), `signer_id`,
`signer_role`, `document_hash` (SHA-256 del payload canonico), `hash_algorithm`, `plugin_payload`
(JSON, per FEA). Il plugin è un `Protocol` (`core/signature.py`) con implementazione `SimpleSignature`
di default; FEA/digital signature si innesta senza toccare il dominio.

## 12. i18n, PDF, ricerca

### 12.1 i18n

- Frontend: `react-i18next`, namespace per modulo (`er.json`, `reports.json`, ...), default `it`,
  secondarie `en`, `fr`. Nessuna stringa in JSX.
- Backend: **codici di errore + parametri**, non frasi (es. `{"code":"er.transition_invalid",
  "params":{"from":"DECEASED","to":"IN_TREATMENT"}}`). La traduzione avviene nel client; i PDF usano
  i cataloghi lato server. Così una sola fonte di verità per ogni lingua.
- Date/ore: `Europe/Rome`, ISO 8601 nelle API, formattazione locale nella UI; i PDF dichiarano il
  fuso.

### 12.2 PDF e modulistica

- Template Jinja2 → HTML (anteprima in browser, stampa, e PDF).
- Renderer PDF dietro `Protocol PdfRenderer`; implementazione primaria WeasyPrint (impaginazione
  CSS, intestazioni, numerazione pagine), con **fallback documentato**: stampa del medesimo HTML dal
  browser in assenza di GTK su Windows. Un adattatore ReportLab per i soli documenti obbligatori è
  previsto come piano B (rischio annotato in `steps/fase_0.md`).
- Ogni PDF archiviato viene salvato con hash e reso immutabile (`document_artifact`).

### 12.3 Ricerca paziente (< 300 ms su 500.000)

1. `patient.search_normalized` (lowercase, senza accenti, spazi compattati, cifre conservate) con
   indice B-tree: match esatto e prefisso (`LIKE 'key%'`), caso più frequente.
2. `patient_fts` FTS5 `tokenize='trigram'` (verificato disponibile: SQLite 3.49.1 su questa
   macchina) per sottostringa ≥ 3 caratteri, colonne `last_name`, `first_name`, `aliases`.
3. Blind index per CF/tessera/STP/ENI.
4. Query unica con `UNION ALL` dei candidati, `LIMIT 25`, cursor (`last_name_key, id`), nessun
   `COUNT(*)` nella UI (solo "altri risultati").
5. Benchmark sintetico 500k righe eseguito in Fase 2 e registrato in `steps/fase_2.md`; se il
   target non è raggiunto su hardware modesto, si documenta il numero reale (nessuna promessa non
   misurata).

## 13. Deployment senza Docker

| Componente | Linux | Windows |
|------------|-------|---------|
| Backend | `systemd` unit (`opencare-api.service`) con `ExecStart=uvicorn opencare.main:app --workers 1 --host 127.0.0.1 --port 8000` | Servizio Windows via NSSM **o** Task Scheduler all'avvio |
| Frontend | build statica servita da Caddy/nginx | idem (Caddy come servizio) |
| TLS | Caddy con CA interna o certificato locale | idem |
| Backup | timer systemd giornaliero: `VACUUM INTO` + cifratura + retention | Task Scheduler + script PowerShell |
| Upgrade | stop servizio → backup → `alembic upgrade head` → start | idem |

Script in `scripts/`: `dev.sh`/`dev.ps1`, `backup.sh`/`backup.ps1`, `install-service-linux.sh`,
`install-service-windows.ps1`, `smoke.sh`. Nessun `docker-compose`.

## 14. Testing

| Livello | Strumento | Cosa copre |
|---------|-----------|------------|
| Unit dominio | pytest + hypothesis | macchina a stati PS (transizioni valide/invalide, terminali, rettifica), regole triage, NEWS2, GCS, ciclo referto, numerazione protocollo, retention |
| Integration | pytest + httpx AsyncClient + SQLite file temporaneo | API + repository, migrazioni, trigger di immutabilità, audit chain, RBAC per endpoint, cifratura round-trip |
| Sicurezza | pytest | 401/403, IDOR su paziente/accesso, rate limit, BTG senza motivo, CSRF/Origin |
| Frontend | Vitest + Testing Library | form triage, validazioni, rendering codici accessibili, i18n |
| E2E | Playwright | accesso PS completo (accettazione→triage→visita→verbale firmato), ricovero da PS, referto con addendum, offline outbox |

Regola: i test delle **regole critiche** (stati, codici, immutabilità referti) sono bloccanti in CI
locale (`scripts/ci.sh`).

## 15. Struttura delle cartelle

```
opencare/
├── README.md
├── docs/
│   ├── 01-architecture.md
│   ├── 02-data-model.md
│   ├── 03-state-machines.md
│   ├── 04-api.md
│   └── 05-decisions.md
├── steps/
│   └── fase_0.md
├── scripts/
│   ├── dev.sh / dev.ps1
│   ├── ci.sh
│   ├── backup.sh / backup.ps1
│   └── install-service-{linux,windows}.*
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/versions/
│   ├── seeds/
│   │   ├── config_defaults.yaml        # ospedale, reparti, codici, target
│   │   ├── icd10_subset.csv            # sottoinsieme con codici usati nei demo
│   │   ├── icd9cm_subset.csv           # per SDO (vedi 05-decisions ADR-14)
│   │   ├── lab_tests.csv
│   │   └── demo_siracusa.py            # dati fittizi realistici
│   ├── opencare/
│   │   ├── main.py
│   │   ├── api/            # deps.py, router.py, pagination.py, errors.py
│   │   ├── core/           # config, security, crypto, audit, events, realtime, pdf, signature, storage, ratelimit
│   │   ├── db/             # session, base, types (EncryptedString, BlindIndex), triggers, uow
│   │   ├── domain/         # er_state_machine, triage_rules, news2, gcs, patient_status, report_lifecycle, protocol, retention, hashing
│   │   ├── modules/        # auth, patients, adt, er, reports, documents, bureaucracy,
│   │   │                   # patient_status, opd, lab, pharmacy, maternal, billing, stats, admin
│   │   └── i18n/           # cataloghi server (PDF, email) it/en/fr
│   └── tests/{unit,integration,e2e,factories}
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── public/{manifest.webmanifest,icons/}
    ├── src/
    │   ├── app/            # providers, router, layout
    │   ├── routes/
    │   ├── features/
    │   ├── components/ui/
    │   ├── lib/{api,i18n,realtime,offline,auth,format}
    │   ├── styles/
    │   └── types/
    ├── sw.ts
    └── tests/
```

## 16. Rischi e limiti noti

1. **WeasyPrint su Windows** richiede GTK: mitigazione = stampa browser + piano B ReportLab.
2. **SDO reale**: il tracciato ministeriale italiano per la scheda di dimissione ospedaliera usa
   ICD-9-CM, non ICD-10; OpenCare supporta entrambi i sistemi di codifica e l'export va validato
   contro le specifiche regionali/ministeriali vigenti prima dell'invio (ADR-14).
3. **Firma grafometrica** richiede hardware/SDK del fornitore: OpenCare offre firma su canvas
   (PNG + hash + metadati) e un'interfaccia plugin.
4. **SQLite single-writer**: adeguato al target dichiarato, non a un policlinico multi-sede.
5. **Offline PS**: nessuna garanzia crittografica forte sul dispositivo client (§6.2); richiede
   tablet aziendali gestiti.
6. **Triage automatico**: le regole producono solo un suggerimento; nessun invio di dati clinici a
   servizi esterni.
