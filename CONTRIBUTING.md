# Contribuire a OpenCare

Grazie per l'interesse. OpenCare è un gestionale ospedaliero open source
distribuito con licenza **AGPL-3.0-or-later**: contribuendo accetti che il tuo
codice sia rilasciato con la stessa licenza.

## Prima di iniziare

- Apri una issue per descrivere bug o proposte non banali, così evitiamo lavoro
  duplicato.
- Non inserire dati di pazienti reali in issue, test o screenshot: usa solo dati
  fittizi.
- Le modifiche che toccano sicurezza, cifratura, audit o dati clinici richiedono
  una descrizione esplicita dell'impatto.

## Ambiente di sviluppo

Requisiti: Python 3.12, Node.js 18+, SQLite ≥ 3.35 con FTS5. Nessun Docker.

```bash
cd opencare-v2

# backend
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -U pip          # Linux/macOS: backend/.venv/bin/python
backend/.venv/Scripts/python -m pip install -e "backend[dev]"

# configurazione (la chiave maestra resta fuori dal repository)
cp .env.example .env
backend/.venv/Scripts/python -m opencare.cli gen-key

# schema, ruoli, permessi, strutture e utente admin
backend/.venv/Scripts/python -m opencare.cli init-db
backend/.venv/Scripts/python -m opencare.cli seed --admin-username admin

# frontend
cd frontend && npm install && npm run dev -- --host 127.0.0.1
```

L'API si avvia con:

```bash
backend/.venv/Scripts/python -m uvicorn opencare.main:app --host 127.0.0.1 --port 8000 --reload
```

## Test e controlli

Eseguire i controlli prima di aprire una merge request:

```bash
cd backend
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check opencare tests migrations
cd ../frontend && npm run build
```

Ogni nuova funzionalità deve arrivare con i test che la coprono; le correzioni di
bug con un test che fallisce senza la correzione.

## Stile del codice

- Python: `ruff` con `line-length = 100`, target 3.12, regole `E, F, I, B, UP`.
- Frontend: JavaScript (niente TypeScript), React 18 con hook, Tailwind per lo
  stile; testi dell'interfaccia in italiano.
- In ogni file sorgente nuovo va mantenuta l'intestazione SPDX
  `AGPL-3.0-or-later` già presente negli altri file.
- Messaggi di errore API nel formato `dominio.codice` (es. `auth.structure_unknown`),
  documentati dove serve.
- Commenti e documentazione in italiano, identificatori in inglese.

## Flusso di lavoro Git

1. Crea un branch descrittivo da `main`: `feat/strutture`, `fix/audit-chain`,
   `docs/api`.
2. Commit piccoli e coerenti, al modo imperativo e in italiano
   (`Corregge il calcolo dell'occupazione dei letti`).
3. Apri una merge request verso `main` con: cosa cambia, perché, come è stato
   verificato (comandi e risultati) e i limiti noti.
4. Non fare merge di una MR con test rossi o con migrazioni non reversibili.

## Cosa non committare

- `.env` e qualsiasi chiave, token o password (`.env.example` sì).
- `data/`, database SQLite, backup, `artifacts/`, log.
- `node_modules/`, `dist/`, ambienti virtuali e cache.

## Migrazioni del database

- Una migrazione per cambiamento, con `upgrade` e `downgrade` funzionanti.
- Non modificare migrazioni già rilasciate: aggiungerne una nuova.
- Aggiornare i test di migrazione (`tests/test_migrations.py`).

## Audit e dati clinici

- Gli eventi di audit sono append-only: non cancellarli né riscriverli, nemmeno
  negli ambienti di sviluppo condivisi.
- Le operazioni su dati clinici devono passare dai service, non dai repository.
- Ogni endpoint nuovo che espone dati sensibili va protetto dal permesso RBAC
  corrispondente e coperto da un test che verifica il 403.

## Segnalare problemi di sicurezza

Non aprire issue pubbliche per vulnerabilità: scrivi in privato ai maintainer
del progetto su GitLab indicando versione, passi di riproduzione e impatto
stimato.

## Licenza dei contributi

Inviando una merge request dichiari di avere il diritto di contribuire il codice
e di accettarne la distribuzione con licenza AGPL-3.0-or-later, senza termini
aggiuntivi.
