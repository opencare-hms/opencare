# Fase 1 — Setup, database, migrazioni, autenticazione, RBAC, audit, BTG

Data: 2026-11-25
Stato: **completata** — 65 test verdi, lint pulito, migrazione reversibile, flusso HTTP
verificato su server reale.

## 0. Decisioni ricevute dal committente

- **Albero di lavoro:** `opencare-v2/`, nuovo e pulito. I documenti della Fase 0
  (`docs/01`–`05`) sono stati copiati qui come riferimento; lo scheletro estraneo in
  `opencare/` (Docker/PostgreSQL/Fernet) **non è stato toccato né usato**.
- **Licenza:** **AGPL-3.0-or-later**, testo completo in `LICENSE`, header SPDX in ogni
  file sorgente.

## 1. Cosa è stato costruito

### 1.1 Fondamenta

| Area | File | Contenuto |
|------|------|-----------|
| Configurazione | `backend/opencare/core/config.py` | pydantic-settings, prefisso `OPENCARE_`, chiave maestra base64 obbligatoria (32 byte), hardening produzione (cookie `Secure`, docs disabilitate) |
| Identificatori | `core/ids.py` | ULID Crockford Base32 (48 bit tempo + 80 bit casuali) |
| Tempo | `core/timeutil.py` | convenzione **datetime naive UTC** su SQLite, serializzazione ISO con `Z` |
| Cifratura | `core/crypto.py` | AES-256-GCM per colonna, HKDF-SHA256 con etichette separate (`column-encryption`, `blind-index`, `access-token`), formato `v1.<base64url>` |
| Blind index | `core/crypto.py` | HMAC-SHA256 su valore normalizzato (CF, tessera, STP/ENI, email) |
| Password | `core/security.py` | Argon2id (m=19 MiB, t=2, p=1), rehash automatico, policy min 12 caratteri |
| Token | `core/security.py` | JWT HS256 15 min (`sub`, `sid`, `typ`, `roles`, `perms_hash`, `jti`); refresh opaco 256 bit salvato solo come SHA-256; CSRF token |
| Errori | `core/errors.py` | `AppError(status, code, params, details)`, indipendente dal framework |
| Audit | `core/audit.py` | JSON canonico + `hash_n = SHA256(hash_{n-1} ‖ canonical_json)` |

### 1.2 Database e modelli

- `db/session.py`: engine `sqlite+aiosqlite`, `NullPool`, PRAGMA WAL/synchronous/
  foreign_keys/busy_timeout/cache/mmap, `isolation_level="IMMEDIATE"` (lock di scrittura
  preso subito), creazione automatica della cartella del file (condivisa con Alembic).
- `db/types.py`: `EncryptedString` trasparente, con **AAD legata alla colonna**
  (`users.email`, `users.phone`, `users.license_number`): copiare un ciphertext in
  un'altra colonna lo rende indecifrabile.
- `db/models/`: `organizations`, `departments`, `rooms`, `beds`, `config_parameters`,
  `users`, `roles`, `permissions`, `user_roles`, `role_permissions`,
  `user_departments`, `user_sessions`, `break_glass_grants`, `audit_log`,
  `audit_chain_head`.
- `db/triggers.py`: trigger `audit_log_no_update` / `audit_log_no_delete` con
  `RAISE(ABORT, 'audit_log is append-only')`, condivisi tra test e migrazione.
- Migrazione **`0001_core`** (`backend/migrations/versions/0001_core.py`), generata con
  Alembic e poi rifinita a mano: 16 tabelle, indici, riga genesis della catena,
  trigger. Downgrade completo verificato.

### 1.3 Dominio, repository, service

- `domain/rbac.py`: **92 permessi** estratti dalla colonna "Permesso" di
  `docs/04-api.md` e **13 ruoli** di sistema con mappatura esplicita.
- `domain/btg.py`: regole pure su motivazione (≥ 30 caratteri), durata (1–60 min),
  scope (`patient`/`clinical`), attività della concessione.
- `domain/actor.py`: attore per l'attribuzione audit (utente, ruolo, IP, user-agent,
  request id).
- `repositories/*`: query senza `commit` (ADR-03). L'audit usa
  `UPDATE audit_chain_head … RETURNING` per serializzare gli scrittori e impedire fork
  della catena in concorrenza.
- `services/auth.py`: login con lockout progressivo, rotazione refresh con
  **rilevamento del riuso** (revoca dell'intera famiglia), logout, cambio password con
  revoca delle altre sessioni, risoluzione dell'access token con controllo della
  sessione a ogni richiesta.
- `services/users.py`: creazione/aggiornamento utenti, assegnazione ruoli, reset
  password, protezione **dell'ultimo amministratore**.
- `services/btg.py`: richiesta/revoca con audit e verifica della concessione attiva.
- `services/seed.py`: seed idempotente di organizzazione (Umberto I di Siracusa),
  8 reparti, catalogo permessi/ruoli, admin.

### 1.4 API (`/api/v1`)

Autenticazione e sicurezza:

| Metodo | Path | Permesso |
|--------|------|----------|
| POST | `/auth/login` | pubblico |
| POST | `/auth/refresh` | cookie + `X-CSRF-Token` |
| POST | `/auth/logout` | autenticato |
| GET | `/auth/me` | autenticato |
| GET | `/auth/sessions` | autenticato |
| DELETE | `/auth/sessions/{id}` | autenticato |
| POST | `/auth/password/change` | autenticato |
| POST | `/auth/break-glass` | `security.btg.request` |
| DELETE | `/auth/break-glass/{id}` | `security.btg.request` |

Amministrazione:

| Metodo | Path | Permesso |
|--------|------|----------|
| GET/POST | `/admin/users` | `admin.users.write` |
| GET/PATCH | `/admin/users/{id}` | `admin.users.write` |
| PUT | `/admin/users/{id}/roles` | `admin.users.write` |
| POST | `/admin/users/{id}/reset-password` | `admin.users.write` |
| GET | `/admin/roles`, `/admin/permissions` | `admin.roles.read` |
| GET | `/admin/audit-log` | `admin.audit.read` |
| GET | `/admin/audit/verify` | `admin.audit.read` |
| GET | `/admin/security/btg` | `admin.security.btg.read` |
| GET | `/health` | pubblico |

Trasversale: errori `{error: {code, params, request_id, details}}`, `X-Request-ID`,
`Cache-Control: no-store`, controllo `Origin` sulle mutazioni, CORS ristretto,
cookie refresh `HttpOnly; SameSite=Strict; Path=/api/v1/auth`, CSRF double-submit.

## 2. Come testarlo (manuale)

### 2.1 Test automatici

```bash
cd opencare-v2/backend
.venv/Scripts/python.exe -m pytest        # Linux/macOS: .venv/bin/python
.venv/Scripts/python.exe -m ruff check opencare tests migrations
```

Atteso: `65 passed` e `All checks passed!`.

### 2.2 Migrazioni (su un file temporaneo)

```bash
cd opencare-v2/backend
.venv/Scripts/python.exe -m pytest tests/test_migrations.py -v
```

Il test applica `0001_core`, controlla tabelle/trigger/testa della catena, esegue il
downgrade a `base` e verifica la rimozione dello schema.

### 2.3 Avvio locale (già eseguito in questa sessione)

```bash
cd opencare-v2
# una volta sola: chiave + schema + seed
backend/.venv/Scripts/python.exe -m opencare.cli gen-key     # incollare in .env
backend/.venv/Scripts/python.exe -m opencare.cli init-db
backend/.venv/Scripts/python.exe -m opencare.cli seed --admin-username admin

backend/.venv/Scripts/python.exe -m uvicorn opencare.main:app \
  --host 127.0.0.1 --port 8000 --reload
```

In questa sessione sono stati creati `.env` (chiave generata, non mostrata), il
database `data/opencare.db` e l'utente **`admin`** con password locale
**`Direzione-2026!`** (solo sviluppo; `must_change_password=true`). Aprire
<http://127.0.0.1:8000/api/v1/docs>.

### 2.4 Verifica manuale con curl

```bash
# login (salva i cookie)
curl -s -c cookies.txt -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Direzione-2026!"}'

# utente e permessi effettivi
TOKEN=...   # access_token dalla risposta
curl -s http://127.0.0.1:8000/api/v1/auth/me -H "Authorization: Bearer $TOKEN"

# break-the-glass (motivo >= 30 caratteri)
curl -s -b cookies.txt -X POST http://127.0.0.1:8000/api/v1/auth/break-glass \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"patient_id":"01ARZ3NDEKTSV4RRFFQ69G5FAV","reason":"Paziente incosciente, necessaria consultazione della cartella pregressa."}'

# catena di audit
curl -s http://127.0.0.1:8000/api/v1/admin/audit/verify -H "Authorization: Bearer $TOKEN"
# -> {"ok":true,"checked":N,"head_matches":true,...}
```

Errori attesi da provare: motivo BTG corto → `422 security.btg_reason_too_short`;
refresh senza header CSRF → `403 auth.csrf_invalid`; endpoint admin con utente
`readonly_auditor` → `403 auth.forbidden` con `params.permission`.

## 3. Verifiche eseguite in questa fase

| Verifica | Esito |
|----------|-------|
| `pytest` (65 test) | **65 passed** |
| `ruff check opencare tests migrations` | **All checks passed** |
| Migrazione `0001_core` upgrade → downgrade `base` | schema creato e rimosso, trigger e testa catena presenti |
| Avvio reale uvicorn su `127.0.0.1:8000` | health 200 |
| Login reale | 200, utente `admin`, 92 permessi, ruolo `admin` |
| Break-the-glass reale | 201, `active=true` |
| Audit dopo le chiamate | 3 eventi, `ok=true`, `head_matches=true` |
| Rotazione refresh reale | 200 con nuovo access token |
| Logout reale | 204, poi `/auth/me` → 401 |
| Swagger UI | 200 |
| Catena verificata da CLI (`verify-audit`) | 3 eventi integri |

Non verificato: interfaccia web (non esiste ancora), benchmark di ricerca (Fase 2),
invio delle notifiche BTG ai responsabili (non c'è ancora un sottosistema notifiche),
test su browser/E2E, deploy su systemd/NSSM.

## 4. Scelte prese e scostamenti documentati

1. **`audit_chain_head`** (tabella tecnica non presente in Fase 0): una riga con
   l'ultimo hash committato, aggiornata con `UPDATE … RETURNING` nella stessa
   transazione dell'evento. Senza di essa due scrittori concorrenti potrebbero leggere
   lo stesso `prev_hash` e creare un fork. Il verificatore controlla anche che la testa
   corrisponda all'ultima riga.
2. **`user_departments`**: aggiunta per rispettare il contratto di `/auth/me`
   ("ruoli, permessi, reparti"); il modello ER della Fase 0 non la mostrava.
3. **Audit di login falliti**: `actor_id` resta nullo (l'utente non è autenticato), il
   tentativo è in `entity_id`/`reason`; nessuna password o hash finisce nell'audit.
4. **Rate limiting**: implementato il solo lockout per utente (`failed_attempts`,
   `locked_until`, 5 tentativi/5 minuti). La tabella generica `rate_limit_bucket`
   prevista dall'architettura è rimandata: senza Redis e con un solo processo il
   lockout copre il rischio principale.
5. **BTG**: `patient_id` è TEXT senza FK finché non esiste `patients` (migrazione
   `0002`). La notifica ai responsabili è per ora l'evento di audit più
   `/admin/security/btg`; il sottosistema notifiche arriverà con le fasi cliniche.
6. **Refresh**: il riuso di un token già ruotato revoca l'intera famiglia e revoca
   anche l'access token corrente, perché la sessione è controllata a ogni richiesta.
7. **Cambio password**: revoca tutte le altre sessioni, mantiene la corrente.
8. **Password temporanee**: generate con requisiti espliciti; restituite una sola
   volta nella risposta di creazione/reset. L'admin locale di sviluppo è stato creato
   con password scelta a mano, non generata.
9. **`config_parameters`, `rooms`, `beds`**: tabelle create in `0001_core` come da
   piano, senza endpoint (arrivano con ADT, Fase 3).
10. **Licenza**: AGPL-3.0-or-later; nessun codice/schema/testo da Open Hospital.

## 5. Limiti noti e prossimo passo

- Nessuna UI: la Fase 1 è solo backend; Swagger è la superficie di prova.
- `must_change_password` è restituito ma non ancora bloccante a livello di API: il
  client dovrà forzare il cambio (Fase 2/14), salvo degradare l'esperienza.
- Nessuna tabella pazienti, quindi il BTG verifica solo la forma dell'ID.
- `privacy.strict_mode` (cifratura dei nomi) non è implementato: appartiene alla
  Fase 2, insieme alla ricerca FTS5.
- La migrazione è unica e non ancora "a catena": dalla Fase 2 ogni migrazione avrà
  `down_revision = '0001_core'`.

**Fase 2 (prossima):** `0002_patients` (anagrafica, identificatori, allergie,
contatti, consensi, stato, fusione), indice normalizzato + FTS5 trigram dietro
`PatientSearchBackend`, API CRUD e ricerca, benchmark misurato su 500.000 anagrafiche.
