# Fase 6 — Documenti, modulistica e firme

Modulistica clinica e amministrativa con modelli versionati, protocollo
progressivo, PDF archiviato, firma semplice con tracciamento e rettifica che non
cancella nulla. Ciclo di vita: DRAFT → ISSUED → SIGNED → RECTIFIED, con
annullamento motivato prima della firma.

## 1. Cosa è stato realizzato

### Dominio puro (`opencare/domain/documents.py`)

- `DOCUMENT_TRANSITIONS` e `check_document_transition`: macchina a stati
  coerente con docs/03 §5. `SIGNED` può solo essere rettificato; `RECTIFIED` e
  `CANCELLED` sono terminali.
- `compute_document_hash`: SHA-256 sull'HTML renderizzato. È l'hash registrato
  nella versione, nella firma e stampato nel PDF, quindi il confronto avviene
  sempre fra valori omogenei.
- `validate_signature`: firma solo da `ISSUED`, metodo ammesso dal catalogo,
  hash ricalcolato dal contenuto conservato uguale all'hash registrato. Se il
  testo è stato alterato la firma viene rifiutata con
  `document.artifact_hash_mismatch`.
- `decode_capture`: accetta PNG in base64 (anche data URL), verifica la firma
  del file e il limite di 512 KB.
- `format_protocol`: `DOC-{anno}-{n:06d}`, generato con la sequenza
  `sequence_counters` di scope `DOCUMENT`.

### Modelli e migrazione `0006_documents`

| Tabella | Ruolo |
|---------|-------|
| `document_templates` | modelli con codice, categoria, lingua, versione corrente |
| `document_template_versions` | corpo Jinja2, header/footer, schema variabili, pubblicazione |
| `clinical_documents` | contenitore: paziente, ricovero/PS, tipo, stato, protocollo, versione corrente |
| `document_versions` | HTML cifrato, dati compilati cifrati, hash, autore, motivo rettifica |
| `document_signatures` | una firma per versione, hash del documento, metodo, firmatario, IP |
| `document_artifacts` | PDF su disco con SHA-256, dimensione, renderer, data |
| `signature_captures` | immagine della firma grafometrica con SHA-256 e dispositivo |

Trigger installati (anche nei test):

- `document_versions_guard_update`: le versioni `ISSUED`, `SIGNED`,
  `RECTIFIED`, `CANCELLED` sono immutabili, con l'unica eccezione della
  transizione `ISSUED` → `SIGNED`, ammessa solo se ogni altro campo resta
  identico (hash, HTML, dati, autore, numero di versione);
- `document_versions_no_delete_issued`: nessuna cancellazione di versioni emesse;
- `document_signatures`, `document_artifacts`, `signature_captures`: append-only.
  Per questo la firma produce un **secondo** artefatto PDF (con la dicitura di
  firma) invece di riscrivere quello emesso: entrambi restano verificabili.

La migrazione estende il CHECK di `sequence_counters.scope` con `DOCUMENT` tramite
`batch_alter_table` ed è reversibile (drop delle sette tabelle e dei trigger).

### Rendering dei modelli (`core/templating.py`)

Jinja2 3.1 in `SandboxedEnvironment`: `StrictUndefined` (un refuso nel modello
fallisce con `document.template_render_failed` invece di produrre un documento
incompleto), autoescape attivo, contesto composto solo da dizionari e stringhe
(mai oggetti ORM). Le variabili disponibili sono elencate da
`GET /document-templates/variables`: dati del paziente, organizzazione, numero
del documento, data odierna e `data.<campo>`. Le variabili obbligatorie sono
verificate prima del rendering (`document.variables_missing` con l'elenco dei
campi mancanti).

### Servizio e API

`DocumentService` gestisce modelli e versioni dei modelli, anteprima HTML,
creazione documenti, nuove versioni/rettifiche, emissione con protocollo, firma,
annullamento, PDF e acquisizione della firma. Ogni operazione scrive un evento di
audit; il dettaglio registra `document.viewed`.

Regole applicate:

- un modello inattivo o una versione non pubblicata non possono essere usati;
- la creazione accetta `template_code` oppure `template_id` e, se indicata, una
  `template_version_id` esplicita;
- il protocollo è assegnato all'emissione, una sola volta per documento;
- una versione `ISSUED` non si modifica: la rettifica di un documento firmato
  crea la versione successiva `RECTIFIED` con motivo ≥ 20 caratteri, lasciando
  intatta la firmata; su documento in bozza `POST /versions` aggiorna la bozza;
  su documento solo emesso risponde 409;
- la firma è ammessa solo `SIMPLE`; `OTP`/`FEA` rispondono
  `document.signature_method_unavailable` (nessuna firma simulata);
- la capture è legata al paziente: usarla per un altro documento risponde
  `document.capture_patient_mismatch`.

Endpoint (17 operazioni):

```
GET    /documents                             document.read
POST   /documents                             document.create
GET    /documents/catalog                     document.read
GET    /documents/{id}                        document.read
GET    /documents/{id}/versions               document.read
POST   /documents/{id}/versions               document.edit
POST   /documents/{id}/issue                  document.issue
POST   /documents/{id}/sign                   document.sign
POST   /documents/{id}/cancel                 document.cancel
GET    /documents/{id}/pdf[?version_no=N]     document.read
POST   /documents/{id}/signature-capture      document.sign
GET    /document-templates                    admin.templates.read
POST   /document-templates                    admin.templates.write
GET    /document-templates/variables          admin.templates.read
POST   /document-templates/{id}/versions      admin.templates.write
POST   /document-templates/{id}/versions/{n}/publish  admin.templates.write
POST   /document-templates/{id}/preview       admin.templates.write
```

Il PDF è servito con header `X-Document-SHA256`; senza `version_no` restituisce
l'artefatto più recente della versione corrente.

### Seed

Quattro modelli idempotenti con prima versione già pubblicata:
`CONSENSO_INFORMATO` (consenso, variabile obbligatoria `procedure`),
`CERTIFICATO_MALATTIA`, `LETTERA_DIMISSIONE`, `TRASFERIMENTO_STRUTTURA`.

## 2. File toccati

Nuovi:

- `backend/opencare/core/templating.py`
- `backend/opencare/domain/documents.py`
- `backend/opencare/db/models/documents.py`
- `backend/opencare/repositories/documents.py`
- `backend/opencare/services/documents.py`
- `backend/opencare/schemas/documents.py`
- `backend/opencare/api/routers/documents.py`
- `backend/migrations/versions/0006_documents.py`
- `backend/tests/test_documents_api.py`
- `steps/fase_6.md`

Modificati:

- `backend/pyproject.toml` (dipendenza `Jinja2>=3.1,<4.0`)
- `backend/opencare/domain/enums.py` (stati, tipi, categorie, scope `DOCUMENT`)
- `backend/opencare/core/pdf.py` (`html_to_text` per il corpo del documento)
- `backend/opencare/core/artifacts.py` (estensione esplicita, per le capture PNG)
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/db/triggers.py` (trigger documenti)
- `backend/opencare/services/seed.py` (modelli di documento)
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/tests/conftest.py` (trigger documenti)
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q` | **144 passed** (4 nuovi test documenti) |
| `ruff check opencare tests migrations scripts` | pulito |
| Migrazione su DB di sviluppo | `0006_documents` applicata (head) |
| Seed | 4 modelli di documento con versione 1 pubblicata |
| Smoke live `127.0.0.1:8000` | consenso creato, emesso `DOC-2026-000001`, PDF 1.465 byte con header SHA-256 coerente, capture PNG, firma `SIMPLE` con nuovo PDF, rettifica v2 `RECTIFIED`, PDF v1 ancora scaricabile, filtro per protocollo/stato corretto |
| Test DB diretti | `UPDATE` di una versione emessa rifiutato dal trigger |

I test coprono: versionamento dei modelli con anteprima e pubblicazione,
variabili obbligatorie mancanti (422), ciclo creazione/emissione/firma/PDF,
rifiuto di `OTP`, rettifica che conserva la versione firmata, capture legata al
paziente e rifiutata su un altro documento, annullamento, immutabilità a livello
SQL e 403 sui modelli per un ruolo clinico.

## 4. Ambiguità e limiti dichiarati

1. **Firma grafometrica**: docs/04 §7 cita la firma su tablet. Qui viene
   acquisita come immagine PNG con SHA-256 e dispositivo, collegata alla firma
   `SIMPLE`; non c'è validazione biometrica né flusso con provider esterno per
   OTP/FEA, che restano dichiarati e rifiutati con 422.
2. **PDF**: il documento è reso con lo stesso `SimplePdfRenderer` della
   refertazione (testo Helvetica, Latin-1), non dall'HTML. L'HTML firmato resta
   conservato cifrato e il suo hash è quello che la firma attesta; il PDF è la
   resa archiviata. Nessun CSS o layout grafico del modello arriva al PDF.
3. **Protocollo**: numerazione annuale per presidio con scope `DOCUMENT`, come
   per cartelle e accessi PS. Il registro di protocollo burocratico (fascicoli,
   corrispondenza, `protocol_entry_id`) resta alla fase dedicata.
4. **Rettifica**: la versione `RECTIFIED` è immutabile e archiviata ma non
   viene firmata automaticamente; per firmarla servirebbe una transizione
   dedicata non prevista da docs/03.
5. **Modelli**: la scrittura è amministrativa via API (`admin.templates.write`),
   senza editor visuale né anteprima con dati reali del paziente: l'anteprima
   usa i dati passati nel corpo della richiesta.
6. **Allegati ai documenti** e cataloghi di frasi non sono previsti da docs/04
   §7 e non sono stati aggiunti.
