# Fase 7 — Burocrazia, protocollo, flussi e archivio

Registro di protocollo immutabile, esportazioni SDO/PS/morbilità con controlli
bloccanti, notifiche obbligatorie con scadenzario, archivio documentale con tag
e regole di conservazione/scarto tracciato.

## 1. Cosa è stato realizzato

### Protocollo

- `protocol_entries` è il registro: una voce per ogni documento emesso, creata
  nella stessa transazione dell'emissione (`DOCUMENT` scope) e mai modificabile
  (trigger `protocol_entries_guard_update` / `_no_delete`).
- Il numero viene dalla numerazione esistente (`sequence_counters`), estesa agli
  ambiti `CERT`, `VERB`, `SDO`, `PS` oltre a `DOCUMENT`.
- `PATCH /protocol/sequences/{id}` corregge solo `prefix`/`next_value`, con
  motivo ≥ 10 e vincolo di non scendere sotto l'ultimo numero emesso
  (`protocol.next_value_behind_register`).
- Esportazione CSV del registro con SHA-256 nell'header.

### Flussi

- `flow_exports`, `flow_export_items`, `flow_issues`: ogni esportazione conserva
  il payload di ogni record e gli esiti dei controlli.
- Tipi implementati: `SDO` (ricoveri dimessi nel periodo), `ER_ACCESSI`
  (accessi PS), `MORBILITA` (diagnosi codificate). Controlli: diagnosi SDO e
  tipo dimissione bloccanti, giorni degenza come warning, triage mancante
  bloccante, accesso ancora aperto come warning.
- Formati `CSV` e `XML`, file archiviato con SHA-256; `validate` rifiuta con 409
  `flow.errors_blocking`, `download` verifica l'hash, `close` solo dopo la
  validazione.

### Notifiche, scadenze, archivio

- Notifiche obbligatorie (malattia infettiva, INAIL, autorità giudiziaria,
  violenza) con destinatario e stato `DRAFT → SENT → ACKNOWLEDGED`, oppure
  `CANCELLED`; la malattia infettiva genera una scadenza a 48 ore.
- Scadenzario `compliance_deadlines` aggiornabile (completata/riprogrammata) con
  audit.
- Archivio: item con titolo, categoria, paziente e documento collegato (copia
  percorso e hash del PDF archiviato), tag many-to-many, ricerca per testo,
  categoria, stato e tag.
- Retention: regole per categoria con anni di conservazione e azione
  (`DELETE`/`ANONYMIZE`/`REVIEW`); `POST /retention/run` mette in
  `PENDING_DISPOSAL` ciò che richiede approvazione e scarta il resto, rimuovendo
  il file solo per azione `DELETE` e solo dentro `artifact_dir`.

### Endpoint (22 operazioni)

```
GET    /protocol/register                  protocol.read
GET    /protocol/register/export           protocol.read
GET    /protocol/sequences                 admin.config.read
PATCH  /protocol/sequences/{id}            admin.config.write
POST   /flows/{flow_type}/build            flow.build
GET    /flows/exports                      flow.read
GET    /flows/exports/{id}                 flow.read
POST   /flows/exports/{id}/validate        flow.validate
GET    /flows/exports/{id}/download        flow.read
POST   /flows/exports/{id}/close           flow.validate
GET    /notifications                      notification.read
POST   /notifications                      notification.create
PATCH  /notifications/{id}                 notification.create
GET    /compliance/deadlines               compliance.read
PATCH  /compliance/deadlines/{id}          compliance.manage
GET    /archive/search                     archive.read
GET    /archive/items                      archive.read
POST   /archive/items                      archive.create
POST   /archive/items/{id}/tags            archive.create
GET    /archive/tags                       archive.read
POST   /archive/tags                       archive.create
GET    /retention-rules                    admin.config.read
POST   /retention-rules                    admin.config.write
POST   /retention/run                      retention.execute
```

## 2. File toccati

Nuovi:

- `backend/opencare/db/models/bureaucracy.py`
- `backend/opencare/repositories/bureaucracy.py`
- `backend/opencare/services/bureaucracy.py`
- `backend/opencare/schemas/bureaucracy.py`
- `backend/opencare/api/routers/bureaucracy.py`
- `backend/migrations/versions/0007_bureaucracy.py`
- `backend/tests/test_bureaucracy_api.py`
- `steps/fase_7.md`

Modificati:

- `backend/opencare/domain/enums.py` (flussi, notifiche, scadenze, archivio,
  ambiti di numerazione)
- `backend/opencare/domain/rbac.py` (`notification.read`, `vaccination.manage`,
  `admin.users.read`)
- `backend/opencare/db/models/__init__.py`, `backend/opencare/db/triggers.py`
- `backend/opencare/services/documents.py` (voce di protocollo all'emissione)
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/tests/conftest.py`, `backend/tests/test_rbac.py` (catalogo permessi
  confrontato con la fonte unica)
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q` | **147 passed** (3 nuovi test burocrazia; RBAC aggiornato) |
| `ruff check opencare tests migrations` | pulito |
| Migrazione su DB di sviluppo | `0007_bureaucracy` applicata (head) |
| Test protocollo | voce creata all'emissione, CSV con SHA-256, correzione numerazione rifiutata se regressiva |
| Test flussi | SDO con 2 errori bloccanti → validazione 409; flusso PS vuoto validato, chiuso e scaricato in XML |
| Test notifiche/archivio | scadenza a 48h creata e chiusa alla presa d'atto; tag, ricerca, retention in due passi (sospensione → scarto) |

## 4. Ambiguità e limiti dichiarati

1. **Flusso vaccinazioni**: rinviato alla Fase 12 perché la tabella
   `vaccinations` nasce lì; da allora `POST /flows/VACCINAZIONI/build` produce
   il flusso dalle somministrazioni del periodo (test in `test_maternal_api.py`).
2. **Esenzioni e convenzioni assicurative** (docs/04 §8) sono collocate nella
   Fase 13 con la fatturazione, dove vivono i permessi `billing.*`.
3. **Registro di protocollo**: oggi si popola con i documenti emessi. Verbali PS,
   certificati e SDO avranno una voce quando i rispettivi moduli li emettono;
   non viene inventato un protocollo per atti che il sistema non produce.
4. **Doppia firma per lo scarto**: docs/02 §8 la cita; qui l'approvazione è un
   flag esplicito nella richiesta, tracciato in audit, non una seconda firma
   grafometrica. Introdurre due firme distinte richiederebbe un flusso di
   approvazione dedicato non specificato.
5. **Scarto fisico**: per `DELETE` il file viene rimosso solo se sta dentro
   `artifact_dir`; per `ANONYMIZE`/`REVIEW` il record viene marcato `DISPOSED`
   senza cancellazione automatica (l'anonimizzazione dei dati collegati è della
   Fase 1, `/patients/{id}/anonymize`).
6. **XML**: schema minimale `<export><record><field name=…>`; non è un tracciato
   ministeriale certificato.
