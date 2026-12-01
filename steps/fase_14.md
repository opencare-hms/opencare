# Fase 14 — Statistiche e amministrazione

Indicatori di ricovero, PS, diagnosi e mortalità con export CSV/PDF;
configurazione di reparti, stanze, letti, parametri, organizzazione, tipi di
dimissione; ruoli e permessi granulari; backup cifrati e informazioni di sistema.

## 1. Cosa è stato realizzato

### Statistiche (docs/04 §15)

- `GET /stats/admissions`: ricoveri, dimissioni, degenza media, ricoveri per
  reparto e occupazione calcolata dai letti occupati.
- `GET /stats/er`: accessi, permanenza media in minuti, distribuzione per stato,
  codice di triage ed esito di chiusura.
- `GET /stats/diagnoses`: codici più frequenti per sistema di codifica.
- `GET /stats/mortality`: decessi, dimissioni, tasso e casi per cartella.
- `GET /stats/export?report=…&format=csv|pdf`: CSV o PDF deterministico;
  `xlsx` risponde 422 `stats.format_not_available` (nessuna libreria fogli nel
  progetto, vedi §4).

### Amministrazione

- CRUD struttura: reparti, stanze, letti (blocco/sblocco con motivo), parametri
  `key/value` JSON, dati dell'organizzazione, tipi di dimissione.
- `GET /admin/codes`: ricerca dei codici diagnosi realmente usati.
- Ruoli: creazione/modifica e sostituzione atomica dei permessi con validazione
  contro il catalogo (`admin.permissions_unknown` se un codice non esiste).
- Backup: copia cifrata del database SQLite (AES-GCM, AAD legato all'id, hash
  SHA-256 del contenuto) in `artifacts/backups/*.ocbackup`; elenco e info sistema
  (versione, migrazione, dimensione DB, spazio libero, ultimo backup).
- Ripristino: `python -m opencare.cli restore-backup --id …` a servizio fermo,
  con copia di sicurezza `.pre-restore` e verifica dell'hash. L'endpoint
  `POST /admin/backups/{id}/restore` risponde 409 `admin.restore_requires_cli`
  indicando il comando: sostituire il file SQLite mentre il server è attivo
  corromperebbe le connessioni aperte.
- Alias `GET /admin/audit-log/verify` accanto a `/admin/audit/verify`.

### Endpoint (31)

```
GET     /stats/admissions, /stats/er, /stats/diagnoses, /stats/mortality   stats.read
GET     /stats/export                                                     stats.read
GET/POST/PATCH /admin/departments, /admin/rooms, /admin/beds              admin.config.read/.write
GET/PATCH /admin/parameters                                               admin.config.read/.write
GET/PUT /admin/organization                                               admin.config.read/.write
GET/POST/PATCH /admin/discharge-types                                     admin.config.read/.write
GET     /admin/codes                                                      admin.config.read
GET/POST/PATCH /admin/roles                                               admin.roles.read/.write
PUT     /admin/roles/{id}/permissions                                     admin.roles.write
POST    /admin/backup                                                     admin.backup
GET     /admin/backups                                                    admin.backup
POST    /admin/backups/{id}/restore                                       admin.backup
GET     /admin/system/info                                                admin.system.read
GET     /admin/audit-log/verify                                           admin.audit.read
```

## 2. File toccati

Nuovi:

- `backend/opencare/repositories/stats.py`
- `backend/opencare/services/stats.py`
- `backend/opencare/api/routers/stats.py`
- `backend/opencare/services/admin_config.py`
- `backend/opencare/schemas/admin_config.py`
- `backend/opencare/api/routers/admin_config.py`
- `backend/tests/test_admin_stats_api.py`
- `steps/fase_14.md`

Modificati:

- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/opencare/api/routers/admin_audit.py` (alias verifica)
- `backend/opencare/cli.py` (`restore-backup`)
- `README.md`

Nessuna migrazione: le tabelle necessarie esistevano già.

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_admin_stats_api.py` | 1 passed |
| `ruff check opencare tests migrations` | pulito |
| Suite completa | **155 passed** |
| Struttura | reparto/duplicato 409 → stanza → letto bloccato con motivo |
| Parametri/organizzazione | valore JSON 30 persistito; ragione sociale aggiornata |
| Ruoli | permessi sostituiti e ordinati; codice inesistente 422 |
| Backup | creato con SHA-256, elencato, info sistema con dimensione DB |
| Statistiche | 1 ricovero, 1 dimissione, degenza media 2, occupazione presente; diagnosi `I10`; mortalità 0 |
| Export | CSV con intestazioni; `xlsx` 422 |

## 4. Ambiguità e limiti dichiarati

1. **`xlsx`**: docs/04 §15 elenca `csv|xlsx|pdf`; non è stata aggiunta una
   dipendenza per i fogli di calcolo, quindi `xlsx` risponde 422 con codice
   esplicito. CSV e PDF sono operativi.
2. **Ripristino**: non eseguibile a caldo; richiede CLI e riavvio. Scelta
   deliberata per non sostituire il file SQLite sotto connessioni attive.
3. **Occupazione**: calcolata dai letti con assegnazione attiva sul totale letti
   del reparto; non distingue letti bloccati né case di degenza temporanee.
4. **Codici**: la ricerca usa i codici già registrati nelle diagnosi; non esiste
   un catalogo ICD completo caricato nel database.
5. **Backup**: contiene l'intero file SQLite cifrato; per installazioni grandi
   servirebbe uno snapshot incrementale, fuori ambito.
