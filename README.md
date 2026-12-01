# OpenCare

Gestionale ospedaliero open source per piccoli e medi presidi, con Pronto Soccorso
completo a cinque codici di triage. Backend Python 3.12 + FastAPI + SQLAlchemy 2 su
SQLite, frontend React + TypeScript (fasi successive).

Licenza: **AGPL-3.0-or-later** (vedi `LICENSE`). Nessun codice, schema o testo è
tratto da Open Hospital: il progetto ne replica solo funzionalità e concetti di
dominio, che non sono proteggibili.

## Stato

| Fase | Contenuto | Stato |
|------|-----------|-------|
| 0 | Architettura, modello dati, macchine a stati, API, ADR | completata (`docs/01`–`05`) |
| 1 | Setup, cifratura, sessioni, RBAC, audit, break-the-glass | completata (`steps/fase_1.md`) |
| 2 | Anagrafica pazienti, ricerca, fusione, configurazioni | completata (`steps/fase_2.md`) |
| 3 | ADT: reparti, letti, ricoveri, trasferimenti, dimissioni | completata (`steps/fase_3.md`) |
| 4 | Pronto Soccorso: accettazione, triage, percorsi, chiusura | completata (`steps/fase_4.md`) |
| 5 | Refertazione: versioni, validazione, firma, PDF, addendum, consegne | completata (`steps/fase_5.md`) |
| 6 | Documenti e modulistica: modelli Jinja2 versionati, protocollo, firme, rettifica | completata (`steps/fase_6.md`) |
| 7 | Burocrazia: protocollo, flussi SDO/PS, notifiche, archivio, retention | completata (`steps/fase_7.md`) |
| 8 | Stato generale: tabellone, "dov'è ora", eventi, storico | completata (`steps/fase_8.md`) |
| 9 | Ambulatorio: agenda, prenotazioni, coda, visite, prescrizioni | completata (`steps/fase_9.md`) |
| 10 | Laboratorio e diagnostica: richieste, risultati, serie, imaging | completata (`steps/fase_10.md`) |
| 11 | Farmacia e magazzino: lotti, movimenti, giacenze, soglie, kit | completata (`steps/fase_11.md`) |
| 12 | Materno-infantile: gravidanza, parto, neonati, vaccinazioni | completata (`steps/fase_12.md`) |
| 13 | Fatturazione e cassa: listini, conti, ticket, fatture, esenzioni | completata (`steps/fase_13.md`) |
| 14 | Statistiche e amministrazione: indicatori, export, configurazione | completata (`steps/fase_14.md`) |

## Requisiti

- Python 3.12 (verificato 3.12.10) e SQLite ≥ 3.35 con FTS5 (verificato 3.49.1)
- Nessun Docker: installazione nativa (vedi `docs/01-architecture.md`, ADR-15)
- Windows: PowerShell o Git Bash; Linux: bash

## Avvio rapido (sviluppo)

```bash
# 1. ambiente virtuale e dipendenze
cd opencare-v2
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -U pip          # Linux: backend/.venv/bin/python
backend/.venv/Scripts/python -m pip install -e "backend[dev]"

# 2. chiave maestra e configurazione
cp .env.example .env
backend/.venv/Scripts/python -m opencare.cli gen-key        # incollare in .env

# 3. schema e dati di base (ruoli, permessi, reparti, utente admin)
backend/.venv/Scripts/python -m opencare.cli init-db
backend/.venv/Scripts/python -m opencare.cli seed --admin-username admin

# 4. server
backend/.venv/Scripts/python -m uvicorn opencare.main:app --host 127.0.0.1 --port 8000 --reload
```

Documentazione interattiva: <http://127.0.0.1:8000/api/v1/docs>

Il comando `seed` genera la password dell'amministratore e la stampa una sola volta
(oppure accetta `--admin-password`). Il primo accesso restituisce
`must_change_password: true`.

> **Nota Windows.** I comandi sopra usano il percorso `Scripts/`; su Linux/macOS
> sostituire con `backend/.venv/bin/python`.

## Test

```bash
cd opencare-v2/backend
.venv/Scripts/python -m pytest            # Linux: .venv/bin/python
```

Copertura delle Fasi 1–6: cifratura AES-GCM e blind index, Argon2id/JWT, rotazione
e riuso dei refresh token, 403 per permesso mancante, catena di audit (inclusa
manomissione rilevata), break-the-glass con motivo obbligatorio, anagrafica
paziente con duplicati/fusione/anonimizzazione, ricerca FTS5, ADT, Pronto
Soccorso, refertazione con versioni immutabili dopo la firma, documenti e
modulistica con modelli versionati, protocollo, firma grafometrica, rettifica
immutabile, PDF e verifica degli hash, migrazioni reversibili.

### Benchmark della ricerca

Il criterio della Fase 2 è una ricerca sotto i 300 ms su 500.000 anagrafiche.
Lo script crea un database temporaneo, carica i dati fittizi e misura il backend:

```bash
cd opencare-v2/backend
.venv/Scripts/python -m scripts.benchmark_patient_search --rows 500000
```

Misura della sessione di sviluppo (Windows, SQLite 3.49.1): peggiore p95
**196,5 ms**, mediana tra 119 e 162 ms secondo la query.

## Struttura

```
backend/
  opencare/
    core/        configurazione, cifratura, sicurezza, audit, ULID
    db/          engine SQLite, tipi cifrati, modelli, trigger
    domain/      cataloghi RBAC, enum e regole pure (nessun framework)
    repositories/ accesso dati (nessun commit)
    search/      PatientSearchBackend + adapter SQLite FTS5 trigram
    services/    casi d'uso e transazioni
    api/         router, dipendenze, gestione errori
  migrations/    Alembic (0001_core … 0012_billing)
  scripts/       benchmark e strumenti operativi
  tests/         pytest
docs/            documenti di progetto (Fase 0)
steps/           riepilogo e verifica di ogni fase
```
