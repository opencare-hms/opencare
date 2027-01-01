# OpenCare

[![Licenza: AGPL-3.0-or-later](https://img.shields.io/badge/licenza-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)](https://www.python.org/)
[![React 18](https://img.shields.io/badge/react-18-61DAFB.svg)](https://react.dev/)
[![CI GitLab](https://gitlab.com/opencare-group/opencare/badges/v0.1.0gtlb/pipeline.svg)](https://gitlab.com/opencare-group/opencare/-/pipelines)
[![CI GitHub](https://github.com/opencare-hms/opencare/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/opencare-hms/opencare/actions/workflows/ci.yml)

Gestionale ospedaliero open source per piccoli e medi presidi, con Pronto Soccorso
completo a cinque codici di triage. Backend Python 3.12 + FastAPI + SQLAlchemy 2 su
SQLite; interfaccia web React 18 + Vite + Tailwind CSS, in JavaScript (nessun
TypeScript). Nessun Docker: installazione nativa.

Licenza: **AGPL-3.0-or-later** (vedi [`LICENSE`](LICENSE)). Nessun codice, schema o
testo è tratto da Open Hospital: il progetto ne replica solo funzionalità e concetti
di dominio, che non sono proteggibili.

- Changelog: [`CHANGELOG.md`](CHANGELOG.md) — versione corrente **0.1.0**
- Come contribuire: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Come citare il software: [`CITATION.cff`](CITATION.cff)
- Esercizio in produzione (installazione, backup, aggiornamenti, go-live):
  [`production.md`](production.md)
- Documentazione di progetto: [`docs/`](docs) (accesso VPN: [`docs/06-accesso-vpn.md`](docs/06-accesso-vpn.md)) e riepiloghi di fase in [`steps/`](steps)

## Stato

Tutte le fasi del piano sono completate (0–14); la versione `0.1.0` è la prima
istantanea pubblica.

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

Interfaccia web: pagine per tutti i moduli (pazienti, ADT, Pronto Soccorso,
refertazione, documenti, burocrazia, ambulatorio, laboratorio e radiologia,
farmacia, materno-infantile, fatturazione, statistiche, amministrazione, strutture),
tema grafico dedicato, download di PDF e CSV.

## Strutture (multi-struttura)

OpenCare serve più strutture dallo stesso database, ognuna con i propri utenti.

- Il login richiede tre campi: **codice struttura**, **username** e **password**.
  Il codice viene normalizzato in maiuscolo (2–16 caratteri).
- La struttura di setup si chiama **Admin Setup** con codice **`SETUP01`** ed è
  creata dal seed insieme all'utente `admin` predefinito. Solo chi appartiene a
  `SETUP01` può creare nuove strutture.
- Dalla pagina **Strutture** (visibile solo a `SETUP01`) si crea una struttura
  indicando codice, nome e le credenziali del primo account `admin`: password
  generata oppure scelta dall'operatore, mostrata una sola volta.
- Lo username è univoco **per struttura**: ogni struttura può avere il proprio
  `admin`, e l'elenco utenti dell'amministrazione mostra solo quelli della
  struttura dell'operatore (ruoli, reset password e modifica inclusi).
- Il nome della struttura compare nella barra del titolo della finestra e in alto
  a sinistra nel menu, al posto del nome del prodotto.
- Limite noto: pazienti e dati clinici non sono ancora partizionati per struttura;
  la separazione attuale riguarda strutture, utenti, ruoli e accessi.

## Requisiti

- Python 3.12 (verificato 3.12.10) e SQLite ≥ 3.35 con FTS5 (verificato 3.49.1)
- Node.js 18+ e npm per l'interfaccia web
- Nessun Docker: installazione nativa (vedi `docs/01-architecture.md`, ADR-15)
- Windows: PowerShell o Git Bash; Linux/macOS: bash

## Avvio rapido (sviluppo)

```bash
# 1. ambiente virtuale e dipendenze backend
cd opencare-v2
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -U pip          # Linux: backend/.venv/bin/python
backend/.venv/Scripts/python -m pip install -e "backend[dev]"

# 2. chiave maestra e configurazione
cp .env.example .env
backend/.venv/Scripts/python -m opencare.cli gen-key        # incollare OPENCARE_MASTER_KEY in .env

# 3. schema e dati di base (ruoli, permessi, reparti, struttura SETUP01, utente admin)
backend/.venv/Scripts/python -m opencare.cli init-db
backend/.venv/Scripts/python -m opencare.cli seed --admin-username admin

# 4. API
backend/.venv/Scripts/python -m uvicorn opencare.main:app --host 127.0.0.1 --port 8000 --reload

# 5. interfaccia web (altro terminale), con proxy /api verso la porta 8000
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

- Interfaccia: <http://127.0.0.1:5173> — al primo accesso usare codice struttura
  `SETUP01`, username `admin` e la password stampata dal comando `seed`.
- Documentazione interattiva dell'API: <http://127.0.0.1:8000/api/v1/docs>
- Il comando `seed` genera la password dell'amministratore e la stampa una sola
  volta (oppure accetta `--admin-password`); stampa anche codice e nome della
  struttura di setup. Il primo accesso restituisce `must_change_password: true`.

> **Nota Windows.** I comandi sopra usano il percorso `Scripts/`; su Linux/macOS
> sostituire con `backend/.venv/bin/python`.

### Accesso da un altro dispositivo (tablet, altro PC)

Il dev server ascolta su `127.0.0.1` per default. Per usare OpenCare da un tablet
sulla stessa rete Wi-Fi:

1. leggere l'indirizzo IPv4 del PC con `ipconfig` (esempio `192.168.0.109`);
2. creare `frontend/.env.local` (non versionato) con `OPENCARE_DEV_HOST=0.0.0.0`:
   il dev server resta raggiungibile da `127.0.0.1` e da tutti gli indirizzi della
   macchina (con un IP specifico risponde solo su quell'indirizzo);
3. aggiungere `http://192.168.0.109:5173` a `OPENCARE_ALLOWED_ORIGINS` in `.env`
   e riavviare l'API: senza questa voce le mutazioni rispondono 403
   (`auth.origin_forbidden`);
4. avviare backend e frontend come sopra e aprire `http://192.168.0.109:5173` dal
   tablet (codice struttura `SETUP01`, username `admin`, password del seed);
5. se Windows chiede di consentire Node.js sulle reti pubbliche/private, accettare
   (una sola volta).

L'API resta in ascolto su `127.0.0.1:8000`: ci arriva il dev server Vite con il
proxy `/api`, quindi non va esposta sulla rete. Se cambia l'IP del PC vanno
aggiornati `frontend/.env.local` e `OPENCARE_ALLOWED_ORIGINS`.

## Installazione in produzione (Ubuntu / Oracle Cloud)

Il progetto non usa Docker (ADR-15). In produzione girano tre componenti nativi:
`uvicorn` come servizio systemd su `127.0.0.1:8000`, `nginx` che serve la build
statica di Vite e inoltra `/api/` all'API, e SQLite in `/opt/opencare/data`.

### Prerequisiti sulla VM

- Ubuntu 24.04 LTS (Python 3.12 nei repository), 1 vCPU, 1 GB di RAM, 20 GB di
  disco; utente `ubuntu` con accesso SSH.
- Nella **Security List** della VCN consentire in ingresso TCP 22 (solo il tuo
  IP), TCP 80 e UDP 51820 (WireGuard). La porta 443 non serve: il sito risponde
  solo dall'interno della VPN.
- Per HTTPS: record DNS `A` del dominio verso l'IP pubblico della VM.

### Installazione

```bash
sudo mkdir -p /opt/opencare && sudo chown ubuntu:ubuntu /opt/opencare
git clone https://github.com/opencare-hms/opencare.git /opt/opencare
cd /opt/opencare
./deploy/install.sh
```

`install.sh` pone quattro domande — dominio (vuoto = solo HTTP), email per
Let's Encrypt, utente amministratore e password (vuoto = la genera lui) — e fa
tutto: pacchetti, utente di servizio, venv, `.env` con chiave maestra e percorsi
assoluti, migrazioni, seed, build del frontend, `opencare-api.service`, sito
nginx, firewall della VM e certificato HTTPS con redirect. È ripetibile:
rilanciato, aggiorna l'installazione senza toccare chiave e database.

Senza dominio l'accesso funziona, ma il cookie di refresh è `Secure` in
produzione e il browser lo scarta: la sessione non sopravvive al ricaricamento.
Quando il DNS punta alla VM basta rilanciare `./deploy/install.sh` con il
dominio (procedura dettagliata in [`production.md`](production.md) §3.0).

Per l'esercizio quotidiano, `./deploy/run.sh` avvia il servizio e stampa
l'indirizzo; `./deploy/run.sh status|logs|restart|stop` copre il resto.

Al termine l'installer stampa la password temporanea di `admin` (codice
struttura `SETUP01`), da cambiare al primo accesso. I file di deploy sono in
[`deploy/`](deploy): `install.sh`, `run.sh`, `opencare-api.service`,
`nginx-opencare.conf` e `env.production.example`.

### Aggiornamento

```bash
cd /opt/opencare
sudo -u opencare git pull
sudo -u opencare backend/.venv/bin/python -m pip install -e "backend"
sudo -u opencare backend/.venv/bin/python -m opencare.cli init-db
sudo -u opencare bash -c "cd /opt/opencare/frontend && npm ci && npm run build"
sudo systemctl restart opencare-api
```

### Log, stato e dati

```bash
systemctl status opencare-api
journalctl -u opencare-api -f
nginx -t && systemctl reload nginx
```

- Database e artefatti (PDF firmati, backup) stanno in `/opt/opencare/data`,
  la chiave maestra in `/opt/opencare/.env`. Per una copia completa servono
  entrambi: senza chiave i dati cifrati sono illeggibili.
- `python -m opencare.cli verify-audit` controlla la catena di audit;
  `restore-backup --id <id>` ripristina un backup cifrato creato dall'app.
- L'IP pubblico Oracle è diverso da quello dell'interfaccia (`hostname -I`):
  senza dominio si apre l'interfaccia con l'IP pubblico, dopo aver aperto la
  porta nella Security List.

## Test e controlli

La CI (GitLab CI e GitHub Actions) esegue gli stessi controlli a ogni push e
merge request: `ruff check`, `pytest` e `npm run build`.

```bash
cd backend
.venv/Scripts/python -m pytest                    # Linux: .venv/bin/python
.venv/Scripts/python -m ruff check opencare tests migrations
.venv/Scripts/python -m opencare.cli verify-audit # catena di audit integra

cd ../frontend
npm run build
```

La suite copre cifratura AES-GCM e blind index, Argon2id/JWT, rotazione e riuso
dei refresh token, 403 per permesso mancante, catena di audit (inclusa manomissione
rilevata), break-the-glass con motivo obbligatorio, anagrafica paziente con
duplicati/fusione/anonimizzazione, ricerca FTS5, ADT, Pronto Soccorso, refertazione
con versioni immutabili dopo la firma, documenti e modulistica, protocollo, firma
grafometrica, rettifica immutabile, PDF e verifica degli hash, ambulatorio,
laboratorio e radiologia, farmacia, materno-infantile, fatturazione, statistiche,
amministrazione, strutture e migrazioni reversibili.

### Benchmark della ricerca

Il criterio della Fase 2 è una ricerca sotto i 300 ms su 500.000 anagrafiche.
Lo script crea un database temporaneo, carica i dati fittizi e misura il backend:

```bash
cd backend
.venv/Scripts/python -m scripts.benchmark_patient_search --rows 500000
```

Misura della sessione di sviluppo (Windows, SQLite 3.49.1): peggiore p95
**196,5 ms**, mediana tra 119 e 162 ms secondo la query.

## Struttura del repository

```
backend/
  opencare/
    core/          configurazione, cifratura, sicurezza, audit, ULID, PDF
    db/            engine SQLite, tipi cifrati, modelli, trigger
    domain/        cataloghi RBAC, enum e regole pure (nessun framework)
    repositories/  accesso dati (nessun commit)
    search/        PatientSearchBackend + adapter SQLite FTS5 trigram
    services/      casi d'uso e transazioni (auth, strutture, clinica, admin)
    api/           router, dipendenze, gestione errori
  migrations/      Alembic (0001_core … 0014_structures)
  scripts/         benchmark e strumenti operativi
  tests/           pytest
frontend/
  src/
    components/    layout, tabelle, dialoghi, campi, icone
    lib/           client API, sessione, download, formattazione
    pages/         una pagina per modulo, inclusa Strutture e Login
docs/               documenti di progetto (Fase 0): architettura, dati, stati, API, ADR
steps/              riepilogo e verifica di ogni fase (0–14)
CHANGELOG.md        storia delle versioni
CONTRIBUTING.md     guida per i contributori
CITATION.cff        metadati di citazione
```

## Sicurezza e dati

- La chiave maestra vive solo in `.env` (mai versionato) insieme al database in
  `data/`: entrambi sono esclusi da Git.
- I dati sensibili sono cifrati (AES-GCM + blind index per la ricerca), le password
  con Argon2id, le sessioni con JWT e refresh token ruotati.
- L'audit è append-only con catena di hash: `verify-audit` rileva manomissioni.
- Le mutazioni richiedono un `Origin` ammesso; in produzione il cookie di refresh è
  sempre `Secure`.

## Contribuire

Leggi [`CONTRIBUTING.md`](CONTRIBUTING.md): setup, test, stile (JavaScript lato web,
ruff lato Python, SPDX `AGPL-3.0-or-later` in ogni sorgente), flusso di branch e
merge request, regole su migrazioni e audit. Le modifiche rilevanti vanno annotate
in [`CHANGELOG.md`](CHANGELOG.md).

## Licenza

Distribuito con licenza **GNU Affero General Public License v3.0 o successiva**
(AGPL-3.0-or-later). Vedi [`LICENSE`](LICENSE) per il testo completo.
