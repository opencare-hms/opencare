# Fase 12 — Materno-infantile e vaccinazioni

Gravidanza con data presunta del parto, visite prenatali con settimana
gestazionale calcolata, parto con neonati che diventano pazienti autonomi,
anagrafe vaccinale con richiami e certificato PDF.

## 1. Cosa è stato realizzato

- `pregnancies` (LMP/EDD, gravida/para, rischio, stato), `prenatal_visits`
  (peso, pressione, settimana, reperti cifrati, incontro collegabile),
  `deliveries` (modalità, settimana, complicanze, équipe, ricovero) e `newborns`
  (Apgar, peso, lunghezza, esito).
- Una sola gravidanza `ACTIVE` per paziente; EDD calcolata da LMP (+280 giorni)
  e viceversa, sempre modificabile dal clinico. La visita aggiorna il livello di
  rischio solo se richiesto esplicitamente.
- Il parto chiude la gravidanza e crea per ogni neonato un paziente separato
  (cartella propria) con next-of-kin "Madre" e legame `newborns.patient_id`; in
  alternativa si può collegare un paziente esistente.
- Anagrafe vaccinale: catalogo `vaccines`, somministrazioni con dose validata
  (1..dosi richieste, data non futura, nessun doppio inserimento), richiami
  calcolati da ultima dose + intervallo, certificato PDF con numero di
  certificato registrato in `vaccination_certificates`.
- Il flusso `VACCINAZIONI` rinviato dalla Fase 7 ora è costruito dalle
  somministrazioni del periodo (CSV/XML, warning se manca il lotto).

### Endpoint (9)

```
POST  /maternal/pregnancies                     maternal.manage
GET   /maternal/pregnancies/{id}                maternal.read
POST  /maternal/pregnancies/{id}/visits         maternal.manage
POST  /maternal/pregnancies/{id}/delivery       maternal.delivery
GET   /maternal/deliveries/{id}                 maternal.read
GET/POST /vaccinations                          vaccination.read / vaccination.manage
GET   /vaccinations/due                         vaccination.read
GET   /vaccinations/certificate/{patient_id}    vaccination.read
GET/POST /vaccines                              vaccination.read / admin.config.write
```

## 2. File toccati

Nuovi:

- `backend/opencare/db/models/maternal.py`
- `backend/opencare/repositories/maternal.py`
- `backend/opencare/services/maternal.py`
- `backend/opencare/schemas/maternal.py`
- `backend/opencare/api/routers/maternal.py`
- `backend/migrations/versions/0011_maternal.py`
- `backend/tests/test_maternal_api.py`
- `steps/fase_12.md`

Modificati:

- `backend/opencare/domain/enums.py`
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_maternal_api.py` | 1 passed |
| `ruff check opencare tests` | pulito |
| Migrazione su DB di sviluppo | `0011_maternal` applicata (head) |
| Flusso | gravidanza a 20 settimane → seconda gravidanza attiva 409 → visita con settimana calcolata → parto vaginale con neonata → gravidanza `DELIVERED`, neonata con cartella propria |
| Vaccini | dose 1 registrata 40 giorni fa → richiamo dose 2 in scadenza e `overdue`; doppia dose 409; certificato PDF valido |
| PDF | header `%PDF-1.4` e `X-Certificate-ID` |

## 4. Ambiguità e limiti dichiarati

1. **Creazione neonato**: il payload del parto accetta dati minimi (nome, sesso)
   e crea la cartella con il cognome della madre; il neonato è un paziente a
   tutti gli effetti e va completato in anagrafica.
2. **Certificato**: è generato dal renderer PDF interno (fallback senza
   dipendenze), non è firmato digitalmente e non passa dalla modulistica
   firmata della Fase 6.
3. **Richiami**: il calcolo usa solo l'intervallo del vaccino; calendari per
   età/coorte e recupero dei ritardi non sono modellati.
4. **Aborto/interruzione**: gli stati `MISCARRIAGE`/`TERMINATED` esistono nel
   modello ma docs/04 §13 non espone un endpoint per registrarli: restano non
   raggiungibili via API finché il contratto non viene esteso.
