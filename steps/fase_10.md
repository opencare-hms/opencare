# Fase 10 — Laboratorio e diagnostica

Catalogo esami con intervalli di riferimento, richieste da qualunque reparto con
priorità e coda di lavoro, risultati con flag calcolato e fotografato,
validazione, serie storiche per paziente e studi di imaging con allegati.

## 1. Cosa è stato realizzato

### Catalogo e risultati

- `lab_tests` + `lab_reference_ranges` (sesso, fascia d'età, limiti e valori
  critici). L'intervallo più specifico viene scelto al momento del risultato.
- `domain/lab.py` puro: `select_range`, `compute_flag`
  (`NORMAL`/`LOW`/`HIGH`/`CRITICAL_LOW`/`CRITICAL_HIGH`), `range_snapshot`,
  `age_on`. Il flag e l'intervallo usato sono salvati nel risultato: cambiare i
  range in seguito non riscrive la storia.

### Richieste e workflow

- `service_requests` / `service_request_items` con tipo
  (`LAB`, `IMAGING`, `CONSULTATION`, `PROCEDURE`), priorità
  (`ROUTINE`/`URGENT`/`STAT`) e priorità di triage per il PS.
- Transizioni: `REQUESTED → ACCEPTED → COLLECTED → IN_PROGRESS/RESULTED →
  VALIDATED`, annullamento solo prima dei risultati.
- `accept`/`collect` (barcode per voce), `results` (una voce per esame, rifiuto
  del doppio inserimento), `validate` (solo con tutte le voci refertate; registra
  validatore e data), `cancel` con motivo ≥ 10.
- Coda di lavoro ordinata per priorità e orario; `GET /lab/results/series`
  restituisce la storia del singolo esame per i grafici.

### Imaging

- `imaging_studies` collegato all'incontro e, se presente, al referto
  (`reports`); allegati multipli in `imaging_attachments` con SHA-256, tipo
  rilevato dai magic bytes (PNG/JPEG/PDF) e limite 8 MB.
- `GET /imaging/studies/{id}` restituisce studio, paziente e allegati.

### Endpoint (16)

```
GET/POST   /lab/tests                       lab.read / lab.catalog.manage
PATCH      /lab/tests/{id}                  lab.catalog.manage
GET/POST   /lab/tests/{id}/ranges           lab.read / lab.catalog.manage
GET        /lab/requests                    lab.read
POST       /lab/requests                    lab.request.create
GET        /lab/requests/{id}               lab.read
POST       /lab/requests/{id}/accept        lab.work
POST       /lab/requests/{id}/collect       lab.work
POST       /lab/requests/{id}/results       lab.result.enter
POST       /lab/requests/{id}/validate      lab.result.validate
POST       /lab/requests/{id}/cancel        lab.request.create
GET        /lab/results/series              lab.read
POST       /imaging/studies                 imaging.create
POST       /imaging/studies/{id}/attachments imaging.create
GET        /imaging/studies/{id}            imaging.read
```

## 2. File toccati

Nuovi:

- `backend/opencare/domain/lab.py`
- `backend/opencare/db/models/lab.py`
- `backend/opencare/repositories/lab.py`
- `backend/opencare/services/lab.py`
- `backend/opencare/schemas/lab.py`
- `backend/opencare/api/routers/lab.py`
- `backend/migrations/versions/0009_lab.py`
- `backend/tests/test_lab_api.py`
- `steps/fase_10.md`

Modificati:

- `backend/opencare/domain/enums.py`
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_lab_api.py` | 1 passed |
| `ruff check opencare tests` | pulito |
| Migrazione su DB di sviluppo | `0009_lab` applicata (head) |
| Flusso | richiesta STAT → accettata → prelevata con barcode → validazione anticipata 409 → risultato 150 mg/dL flag `HIGH` con snapshot → validato |
| Serie | un punto storico con flag, ordinato per data |
| Imaging | studio TC + allegato PNG con hash e dettaglio paziente |

## 4. Ambiguità e limiti dichiarati

1. **Referto di laboratorio**: la validazione registra validatore e data; il PDF
   firmato resta del modulo di refertazione (Fase 5), che riceve i contenuti via
   `POST /reports`. Non viene creato automaticamente un referto con un modello
   arbitrario.
2. **`IN_PROGRESS`**: usato quando solo una parte delle voci è refertata; non ha
   un endpoint dedicato.
3. **Allegati imaging**: memorizzati su filesystem con hash; non c'è viewer DICOM
   né integrazione PACS (fuori ambito).
4. **Intervalli**: un solo intervallo "migliore" per risultato; le regole
   pediatriche si esprimono con fasce d'età, non con formule.
