# Fase 5 — Refertazione

Referto come contenitore stabile e versioni immutabili dopo la firma: ciclo
DRAFT → IN_VALIDATION → VALIDATED → SIGNED → RECTIFIED, con annullamento
motivato, PDF archiviato e verificabile, addendum che non cancella nulla,
consegne tracciate.

## 1. Cosa è stato realizzato

### Dominio puro (`opencare/domain/reports.py`)

- `REPORT_TRANSITIONS` e `check_report_transition`: macchina a stati di
  docs/03 §5; le versioni `SIGNED`, `RECTIFIED`, `CANCELLED` sono immutabili.
- `compute_body_hash`: SHA-256 sul payload canonico
  (`content`, `plain_text`, `diagnosis`, `icd10_code`) serializzato con chiavi
  ordinate, UTF-8 e separatori compatti. È l'unico hash usato da firma, PDF e
  verifica, quindi il confronto è sempre fra valori omogenei.
- `validate_submit`: un referto va in validazione solo con testo ≥ 10 caratteri
  o contenuto strutturato non vuoto.
- `validate_for_signature`: firma solo da `VALIDATED`, metodi ammessi dal
  catalogo, hash dell'artefatto coerente con il contenuto.
- `validate_addendum`: solo da `SIGNED`/`RECTIFIED`, motivo ≥ 20 caratteri.
- `sections_from_content`: le sezioni (`{"sections":[{"title","text"}]}`)
  alimentano il PDF in modo deterministico.

### Modelli e migrazione `0005_reports`

| Tabella | Ruolo |
|---------|-------|
| `report_templates` | modelli di referto con specialità, tipo e schema variabili |
| `reports` | contenitore: paziente, ricovero, tipo, stato, versione corrente |
| `report_versions` | contenuto cifrato, hash, diagnosi/ICD, autore, addendum |
| `report_signatures` | una firma per versione, hash del documento, metodo, IP |
| `report_artifacts` | PDF su disco con SHA-256, dimensione, renderer, data |
| `report_deliveries` | canale, destinatario cifrato, autore, presa visione |

Trigger installati (anche nei test):

- `report_versions_guard_update` / `report_versions_no_delete_signed`: nessuna
  modifica o cancellazione di versioni `SIGNED`, `RECTIFIED`, `CANCELLED`;
- `report_signatures`, `report_artifacts`, `report_deliveries`: append-only.

La migrazione è reversibile e non tocca le tabelle FTS né i CHECK esistenti.

### Servizio e API

`ReportService` gestisce creazione (paziente attivo, ricovero coerente, modello
attivo), nuove versioni, patch solo su bozze, invio/restituzione/validazione,
firma, addendum, annullamento, PDF, verifica, consegne e anteprima. Ogni
operazione scrive un evento di audit; il dettaglio registra `report.viewed`.

Regole applicate:

- validatore diverso dall'autore (`report.validator_must_differ`, disattivabile
  con `OPENCARE_REPORT_REQUIRE_DISTINCT_VALIDATOR=false`);
- un referto firmato non si annulla e non si modifica: la rettifica è un
  addendum versionato;
- la firma `SIMPLE` registra l'hash e produce il PDF; `OTP`/`FEA` rispondono
  `report.signature_method_unavailable` (nessuna firma simulata);
- la consegna è ammessa solo per referti firmati o rettificati.

Endpoint `/api/v1/reports` (21 operazioni):

```
GET    /reports                          report.read
POST   /reports                          report.create
GET    /reports/templates                report.read
GET    /reports/templates/{id}           report.read
POST   /reports/preview                  report.create   (PDF, nessun salvataggio)
GET    /reports/{id}                     report.read
GET    /reports/{id}/versions            report.read
POST   /reports/{id}/versions            report.version.edit
GET    /reports/{id}/versions/{v}        report.read
PATCH  /reports/{id}/versions/{v}        report.version.edit
POST   /reports/{id}/versions/{v}/submit    report.version.submit
POST   /reports/{id}/versions/{v}/return    report.version.review
POST   /reports/{id}/versions/{v}/validate  report.version.validate
POST   /reports/{id}/versions/{v}/sign      report.version.sign
POST   /reports/{id}/versions/{v}/addendum  report.version.rectify
POST   /reports/{id}/versions/{v}/cancel    report.version.cancel
GET    /reports/{id}/versions/{v}/pdf       report.read
GET    /reports/{id}/versions/{v}/verify    report.read
GET    /reports/{id}/deliveries          report.read
POST   /reports/{id}/deliveries          report.deliver
```

### PDF

`core/pdf.py` definisce il `Protocol PdfRenderer` e l'implementazione
`SimplePdfRenderer`: PDF 1.4 con Helvetica, codifica Latin-1, impaginazione a
righe, piè di pagina con paginazione e numero di pagina. È il **fallback
documentato** previsto da docs/01 §12.2, dato che WeasyPrint richiede GTK e il
progetto non usa Docker. L'output è deterministico: stessi contenuti, stessi
byte.

`core/artifacts.py` salva i PDF in `OPENCARE_ARTIFACT_DIR` (default
`./data/artifacts`) con nome che include lo SHA-256: sovrascrivere un artefatto
con byte diversi cambierebbe il nome. La verifica rilegge il file e confronta
l'hash memorizzato.

### Seed

Quattro modelli di referto idempotenti: `RAD_DEFAULT` (Radiologia),
`LAB_DEFAULT` (Laboratorio), `PS_DEFAULT` (Pronto Soccorso), `DIM_DEFAULT`
(Degenza), con variabili documentate e restituite da `/reports/templates`.

## 2. File toccati

Nuovi:

- `backend/opencare/core/pdf.py`
- `backend/opencare/core/artifacts.py`
- `backend/opencare/domain/reports.py`
- `backend/opencare/db/models/reports.py`
- `backend/opencare/repositories/reports.py`
- `backend/opencare/services/reports.py`
- `backend/opencare/schemas/reports.py`
- `backend/opencare/api/routers/reports.py`
- `backend/migrations/versions/0005_reports.py`
- `backend/tests/test_reports_api.py`
- `steps/fase_5.md`

Modificati:

- `backend/opencare/domain/enums.py` (stati, tipi, metodi firma, canali, hash)
- `backend/opencare/core/config.py` (`artifact_dir`,
  `report_require_distinct_validator`)
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/db/triggers.py` (trigger refertazione)
- `backend/opencare/services/seed.py` (modelli di referto)
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/tests/conftest.py` (trigger e cartella artefatti temporanea)
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q` | **140 passed** (5 nuovi test refertazione) |
| `ruff check opencare tests migrations scripts` | pulito |
| Migrazione su DB di sviluppo | `0005_reports` applicata |
| Seed | 4 modelli di referto |
| Smoke live `127.0.0.1:8000` | referto creato, inviato, autovalidazione rifiutata (409 `report.validator_must_differ`), validato da altro medico, firmato `SIMPLE`, PDF 1.355 byte, `verify` con hash/firma/PDF tutti coerenti, addendum v2 `RECTIFIED`, consegna `PORTAL` |
| Struttura PDF | header `%PDF-1.4`, `startxref` valido, 6 oggetti con offset corretti, `%%EOF` |
| `verify-audit` | 48 eventi, catena integra |

I test coprono: ciclo completo con PDF e verifica, rifiuto dell'autovalidazione,
firma OTP non disponibile, immutabilità dopo la firma (anche con `UPDATE` SQL
diretto), addendum che conserva la versione firmata, annullamento, consegne
bloccate prima della firma, modelli/anteprima/filtri.

## 4. Ambiguità e limiti dichiarati

1. **Firma OTP/FEA**: richiedono un provider esterno e credenziali reali; non
   sono simulate. Sono dichiarate nel catalogo e rifiutate con 422 esplicito.
   La firma semplice registra hash, firmatario, ruolo, IP e timestamp.
2. **Addendum**: la versione di rettifica è immutabile ma non viene firmata
   automaticamente; può essere firmata solo una versione `VALIDATED`, quindi
   l'addendum resta `RECTIFIED` con il proprio PDF e hash verificabile. Se il
   presidio richiede la firma anche sugli addendum, va introdotta una
   transizione dedicata (docs/03 non la specifica).
3. **PDF**: non usa WeasyPrint/Jinja2; il renderer proprio è il fallback
   documentato. La resa è testuale (Helvetica, Latin-1), senza CSS,
   intestazioni grafiche o loghi. Sostituibile implementando `PdfRenderer`.
4. **Modelli di referto**: sola lettura via API; la scrittura dei modelli è una
   funzione amministrativa non prevista da docs/04 §6 e non è stata inventata.
5. **Allegati e frasi predefinite** (`report_attachments`, `/reports/phrases`)
   non sono esposti da docs/04 §6: rinviati alla fase che tratterà allegati e
   cataloghi.
6. **Documenti e modulistica** (docs/04 §7: `/documents`, firma grafometrica,
   protocollo, modelli Jinja2) sono un modulo distinto: questa fase copre la
   refertazione; la modulistica resta per la fase successiva.
7. **Protocollo del referto**: il numero progressivo è previsto per i documenti
   (§7), non per i referti; qui l'identità è l'ULID e la versione.
