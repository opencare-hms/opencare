# Fase 9 — Ambulatorio e agenda

Ambulatori con slot generati a intervalli regolari, prenotazione con vincolo di
unicità, check-in con ticket di coda, visita ambulatoriale che apre un incontro
`OUTPATIENT`, prescrizioni e follow-up.

## 1. Cosa è stato realizzato

- `clinics`, `appointment_slots`, `appointments`, `queue_tickets`, `opd_visits`,
  `prescriptions`. Uno slot ha al più un appuntamento (vincolo DB); un solo
  appuntamento per visita e una sola visita per incontro.
- Generazione slot per giorno/intervallo con durata dell'ambulatorio; salta gli
  orari già esistenti per lo stesso clinico.
- Agenda giornaliera per ambulatorio/clinico con stato slot, appuntamento e
  paziente.
- Prenotazione: slot libero, ambulatorio attivo, paziente attivo; spostamento su
  altro slot libero o annullamento motivato (≥ 10) che libera lo slot.
- Check-in: `SCHEDULED → CHECKED_IN` con ticket numerato per ambulatorio/giorno.
- Apertura visita da appuntamento (solo dopo check-in) o accesso diretto:
  crea l'incontro `OUTPATIENT`, porta il paziente in `IN_OUTPATIENT`, aggiorna
  appuntamento e ticket.
- Chiusura: diagnosi obbligatoria, chiude l'incontro, completa appuntamento e
  ticket, riporta il paziente a `NONE` con storico.
- Prescrizioni (`DRUG`, `EXAM`, `REFERRAL`, `CERTIFICATE`) con payload cifrato e
  documento collegabile; follow-up che crea slot e appuntamento collegato alla
  visita.

### Endpoint (15)

```
GET/POST   /opd/clinics                    opd.read / admin.config.write
GET        /opd/agenda                     opd.read
POST       /opd/slots                      opd.schedule
PATCH      /opd/slots/{id}                 opd.schedule
DELETE     /opd/slots/{id}                 opd.schedule
POST       /opd/appointments               opd.book
PATCH      /opd/appointments/{id}          opd.book
POST       /opd/appointments/{id}/check-in opd.checkin
GET        /opd/queue                      opd.read
POST       /opd/visits                     opd.visit.create
GET        /opd/visits/{id}                opd.read
POST       /opd/visits/{id}/close          opd.visit.create
POST       /opd/visits/{id}/prescriptions  opd.prescribe
GET        /opd/visits/{id}/prescriptions  opd.read
GET/POST   /opd/visits/{id}/follow-ups     opd.read / opd.book
```

## 2. File toccati

Nuovi:

- `backend/opencare/db/models/opd.py`
- `backend/opencare/repositories/opd.py`
- `backend/opencare/services/opd.py`
- `backend/opencare/schemas/opd.py`
- `backend/opencare/api/routers/opd.py`
- `backend/migrations/versions/0008_opd.py`
- `backend/tests/test_opd_api.py`
- `steps/fase_9.md`

Modificati:

- `backend/opencare/domain/enums.py`
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_opd_api.py` | 1 passed |
| `ruff check opencare tests` | pulito |
| Migrazione su DB di sviluppo | `0008_opd` applicata (head) |
| Flusso | 3 slot generati, prenotazione, doppia prenotazione 409, check-in ticket 1, coda, visita, prescrizione, follow-up a 6 mesi, chiusura con diagnosi e ritorno a `NONE` |
| Slot | blocco e annullamento di slot liberi; agenda aggiornata a `COMPLETED` |

## 4. Ambiguità e limiti dichiarati

1. **Referto/prescrizione**: la prescrizione memorizza il payload e può
   collegare un documento già emesso; non genera automaticamente un PDF firmato
   (modulistica della Fase 6).
2. **Follow-up**: crea un appuntamento con slot dedicato; non è un piano
   terapeutico ricorrente (non previsto da docs/04 §10).
3. **Coda**: numerazione per ambulatorio e giorno, senza gestione di sportelli
   multipli o chiamata vocale.
4. **`NO_SHOW`**: lo stato è previsto dal modello ma non c'è un job automatico
   di tolleranza; va impostato da un'azione esplicita (non esposta per non
   inventare un endpoint fuori contratto).
