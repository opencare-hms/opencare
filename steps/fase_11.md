# Fase 11 — Farmacia e magazzino

Anagrafiche di farmaci e dispositivi, lotti con scadenza, movimenti append-only,
giacenze calcolate, soglie per reparto, kit di emergenza con controlli firmati e
report dei consumi.

## 1. Cosa è stato realizzato

### Catalogo e lotti

- `suppliers`, `pharmacy_items` (farmaco, dispositivo, presidio, reagente; flag
  stupefacente) e `pharmacy_lots` con scadenza, costo e fornitore. Il carico
  iniziale crea il lotto **e** il movimento `RECEIPT` nella stessa transazione.
- `stock_movements` append-only (trigger `stock_movements_no_update/delete`):
  `RECEIPT`, `ISSUE_DEPARTMENT`, `ISSUE_PATIENT`, `ISSUE_ER`, `RETURN`,
  `DISPOSAL_EXPIRED`, `ADJUSTMENT_INVENTORY` (con motivazione).
- La giacenza non è memorizzata: è la somma firmata dei movimenti. Le uscite
  verificano il saldo del lotto (o dell'articolo) e rifiutano il negativo con
  `pharmacy.insufficient_stock`.

### Soglie, allerte e kit

- `stock_thresholds` per articolo e, opzionalmente, per reparto.
- `GET /pharmacy/alerts` aggrega lotti scaduti o in scadenza entro 90 giorni,
  articoli sotto soglia (centrale o di reparto) e kit con ultimo controllo
  incompleto; include il valore del magazzino centrale calcolato sui lotti.
- Kit di emergenza con composizione e controlli periodici: il controllo
  incompleto richiede una descrizione delle difformità e apre uno scadenzario
  `KIT_CHECK` a 3 giorni (`compliance_deadlines`).
- Consumi per reparto/periodo dalle uscite (`ISSUE_*`).

### Endpoint (12)

```
GET/POST   /pharmacy/items                    pharmacy.read / pharmacy.catalog.manage
PATCH      /pharmacy/items/{id}               pharmacy.catalog.manage
GET/POST   /pharmacy/lots                     pharmacy.read / pharmacy.stock.manage
GET/POST   /pharmacy/movements                pharmacy.read / pharmacy.stock.manage
GET        /pharmacy/stock                    pharmacy.read
GET        /pharmacy/alerts                   pharmacy.read
GET/POST   /pharmacy/thresholds               pharmacy.read / pharmacy.catalog.manage
GET/POST   /pharmacy/emergency-kits           pharmacy.read / pharmacy.catalog.manage
GET        /pharmacy/emergency-kits/{id}      pharmacy.read
POST       /pharmacy/emergency-kits/{id}/checks pharmacy.kit.check
GET        /pharmacy/reports/consumption      pharmacy.read
GET/POST   /pharmacy/suppliers                pharmacy.read / pharmacy.catalog.manage
```

## 2. File toccati

Nuovi:

- `backend/opencare/db/models/pharmacy.py`
- `backend/opencare/repositories/pharmacy.py`
- `backend/opencare/services/pharmacy.py`
- `backend/opencare/schemas/pharmacy.py`
- `backend/opencare/api/routers/pharmacy.py`
- `backend/migrations/versions/0010_pharmacy.py`
- `backend/tests/test_pharmacy_api.py`
- `steps/fase_11.md`

Modificati:

- `backend/opencare/domain/enums.py`, `backend/opencare/db/triggers.py`
- `backend/opencare/db/models/__init__.py`
- `backend/opencare/api/deps.py`, `backend/opencare/api/app.py`
- `backend/tests/conftest.py`
- `README.md`

## 3. Verifiche eseguite

| Verifica | Esito |
|----------|-------|
| `pytest -q tests/test_pharmacy_api.py` | 1 passed |
| `ruff check opencare tests` | pulito |
| Migrazione su DB di sviluppo | `0010_pharmacy` applicata (head) |
| Flusso | lotto 100 pz → soglia 120 → allerte `LOW_STOCK` + `LOT_EXPIRING` → uscita 30 al reparto (centrale 70, reparto 30) → consumi 30 |
| Kit | controllo incompleto con difformità → allerta e scadenza; controllo completo → rientra |
| Append-only | `UPDATE stock_movements` respinto dal trigger |

## 4. Ambiguità e limiti dichiarati

1. **REPARTI**: `stock` per reparto espone i quantitativi trasferiti con
   `ISSUE_DEPARTMENT`, non un inventario fisico riconciliato; il rientro dal
   reparto si registra come `RETURN` al centrale.
2. **Scorte per paziente**: `ISSUE_PATIENT` richiede `patient_id` ma non genera
   automaticamente una riga di conto (la fatturazione è la Fase 13).
3. **Allergie**: non esiste un controllo automatico allergie/farmaco perché il
   modello allergie è testo libero cifrato; il controllo resta clinico.
4. **Valore magazzino**: calcolato sull'ultimo costo del lotto, senza media
   ponderata né rivalutazione.
