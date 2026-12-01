# Fase 13 — Fatturazione e cassa

Listini e voci di prezzo, conti per paziente/ricovero/accesso PS, ticket con
esenzione, pagamenti append-only con ricevuta, fatture, sessioni di cassa con
quadratura, catalogo esenzioni e convenzioni assicurative.

## 1. Cosa è stato realizzato

- `price_lists`/`price_items` (servizio, ticket, farmaco, dispositivo, altro) con
  importo e validità; il prezzo è fotografato nella riga di conto.
- `charges`/`charge_items`: totale ricalcolato dalle righe; sconto della
  convenzione applicato al momento dell'aggiunta; conto `OPEN` → `CLOSED` solo
  con saldo zero.
- Ticket PS: voce di tipo `TICKET`; se il paziente ha un'esenzione valida alla
  data, la riga è registrata con importo 0 e `ticket_exempt=true` (tracciabilità
  completa, non soppressione).
- `payments` append-only (trigger): metodi `CASH/CARD/POS/TRANSFER`, rimborso
  come riga negativa `REFUND`; pagamento CASH richiede una sessione di cassa
  aperta per l'operatore; rifiuto di incassi oltre il saldo e di storni oltre il
  pagato.
- Fattura dal conto chiuso con dati fiscali cifrati e numerazione progressiva
  annuale (`FATT-AAAA-NNNNNN`), ricevuta (`RCP-AAAA-NNNNNN`) e PDF per entrambe.
- Cassa: apertura con fondo, chiusura con contato, atteso (fondo + contanti di
  sessione) e differenza registrata; una sessione chiusa non si riapre.
- Catalogo `exemption_codes`, assegnazione al paziente con validità,
  `insurance_agreements` con sconto percentuale.

### Endpoint (16)

```
GET/POST  /billing/price-lists                     billing.read / billing.manage
GET/POST  /billing/price-lists/{id}/items          billing.read / billing.manage
POST      /billing/charges                         billing.manage
GET       /billing/charges/{id}                    billing.read
POST      /billing/charges/{id}/items              billing.manage
POST      /billing/charges/{id}/ticket             billing.manage
POST      /billing/charges/{id}/payments           billing.cash
POST      /billing/charges/{id}/close              billing.manage
POST      /billing/invoices                        billing.invoice
GET       /billing/invoices/{id}/pdf               billing.read
GET/POST  /billing/cash-sessions                   billing.cash
POST      /billing/cash-sessions/{id}/close        billing.cash
GET       /billing/receipts/{id}/pdf               billing.read
POST      /billing/patients/{id}/exemptions        billing.exemption.manage
GET/POST  /exemptions                              billing.exemption.manage
GET/POST  /insurance-agreements                    billing.manage
```

## 2. File toccati

Nuovi:

- `backend/opencare/db/models/billing.py`
- `backend/opencare/repositories/billing.py`
- `backend/opencare/services/billing.py`
- `backend/opencare/schemas/billing.py`
- `backend/opencare/api/routers/billing.py`
- `backend/migrations/versions/0012_billing.py`
- `backend/tests/test_billing_api.py`
- `steps/fase_13.md`

Modificati:

- `backend/opencare/domain/enums.py` (scopi `INVOICE`, `RECEIPT`; trigger)
- `backend/opencare/db/triggers.py`
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/tests/conftest.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_billing_api.py` | 1 passed |
| `ruff check opencare tests` | pulito |
| Migrazione su DB di sviluppo | `0012_billing` applicata (head) |
| Flusso | conto 100 € → ticket esente 0 → CASH senza sessione 409 → sessione con fondo 100 → 60 contanti + 40 carta → storno −20 → saldo 20 → incasso 20 → chiusura |
| Fattura | numero `FATT-…`, PDF `%PDF-1.4`; ricevuta PDF `RCP-…` |
| Cassa | chiusura contato 160 = atteso 160, differenza 0; riapertura 409 |
| Append-only | `UPDATE payments` respinto dal trigger |

## 4. Ambiguità e limiti dichiarati

1. **Ticket automatico alla chiusura PS**: docs/02 lo descrive come automatico
   alla chiusura dell'accesso; qui è un endpoint esplicito
   (`POST /billing/charges/{id}/ticket`) perché la chiusura PS della Fase 4 non
   conosce listini. L'integrazione automatica richiederebbe di collegare
   `er_closures.ticket_due` al conto.
2. **Esenzione**: l'assegnazione al paziente non è prevista da docs/04 §14; è
   stata aggiunta come `POST /billing/patients/{id}/exemptions` per rendere
   calcolabile il ticket.
3. **Fattura elettronica**: il PDF è generato internamente; non c'è invio a SDI
   né firma digitale.
4. **Convenzioni**: lo sconto è applicato alle nuove righe; cambiarlo non
   riscrive le righe già inserite.
