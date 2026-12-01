# Fase 8 — Stato generale e ricerca "dov'è ora"

Una sola verità sul luogo del paziente, derivata dagli eventi dei moduli, con
tabellone per reparto, ricerca rapida, feed dei cambi stato e storico
append-only già introdotto nella Fase 2.

## 1. Cosa è stato realizzato

- `GET /status/board`: pazienti presenti (`patient_status.location_type <> NONE`,
  paziente attivo) con reparto/stanza/letto, condizione clinica, banner di
  allerta attivi e riepilogo per luogo e reparto.
- `GET /status/locate?q=`: ricerca per numero di cartella esatto o nome/cognome
  parziale; restituisce luogo corrente, reparto e allerte.
- `GET /status/events?since=`: feed dei cambi di stato da
  `patient_status_history` (ordinato per `from_at`, filtrabile per timestamp),
  pensato per polling; nessun dato clinico oltre a luogo e condizione.
- `GET /patients/{id}/status/history`: storico completo già esposto dalla Fase 2,
  qui usato insieme a `PUT /patients/{id}/status` per l'override manuale
  motivato (`patient.status.override`), che resta in storico con
  `source_event=manual_override` e viene superato dal successivo evento di
  modulo.

La proiezione `patient_status` continua a essere aggiornata da ADT e PS (e lo
sarà da ambulatorio e laboratorio): il servizio di stato non duplica la logica
di derivazione, la legge.

### Endpoint (3 nuovi)

```
GET /status/board      patient.read
GET /status/locate     patient.read
GET /status/events     patient.read
```

## 2. File toccati

Nuovi:

- `backend/opencare/repositories/status.py`
- `backend/opencare/services/status.py`
- `backend/opencare/schemas/status.py`
- `backend/opencare/api/routers/status.py`
- `backend/tests/test_status_api.py`
- `steps/fase_8.md`

Modificati:

- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_status_api.py` | 2 passed |
| `ruff check opencare tests` | pulito |
| Tabellone | paziente ricoverato presente con reparto e allergia attiva |
| Locate | ricerca per cartella restituisce il luogo corrente |
| Eventi | filtro `since` nel futuro esclude l'evento |
| Override | motivo corto rifiutato (400 Pydantic), luogo invalido 422, override valido in storico e nuova proiezione |

## 4. Ambiguità e limiti dichiarati

1. **Feed eventi**: implementato in polling come da docs/04 §9; l'SSE del
   tabellone PS resta il canale realtime della Fase 4. Non è stato aggiunto un
   secondo canale SSE.
2. **Derivazione**: il servizio legge la proiezione mantenuta dai moduli; non
   ricalcola la catena dagli eventi in caso di arrivo fuori ordine (la
   sincronizzazione offline è della fase PWA).
3. **Banner**: restituiti come dati (`alerts`) con tipo e severità; la resa
   grafica non-color-only è responsabilità del frontend.
