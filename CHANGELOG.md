# Changelog

Tutte le modifiche rilevanti di OpenCare sono documentate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il
progetto adotta il [Versionamento Semantico](https://semver.org/lang/it/).
Le voci sono in italiano, come il resto della documentazione di progetto.

## [Non rilasciato]

### Aggiunto

- Portale VPN pubblico `/vpn`: login con nome utente e password di OpenCare (senza codice struttura e senza codice monouso), QR e download del file `.conf` del proprio dispositivo WireGuard (il dispositivo ha lo stesso nome dell'utente). Endpoint `POST /api/v1/vpn/login` e `GET /api/v1/vpn/config`; i file sono pubblicati in `data/vpn-clients` da `deploy/wg-add-client.sh` e `deploy/install.sh`; nginx espone solo `/vpn` e `/api/v1/vpn/` da internet. Per il portale serve aprire TCP 443 nella Security List.

## [0.2.0] - 2027-01-01

Seconda versione pubblica: integrazione Orthanc, referti speculari, controllo
slot con username, correzioni a installazione, VPN e firewall.

### Aggiunto

- Referti speculari: i referti di Radiologia e Pronto Soccorso compaiono anche nel registro Referti (`reports`) con `source_type`/`source_id`; sezioni "Prossimi appuntamenti" (slot dell'ambulatorio) e "Farmaci" (catalogo farmacia) nei referti, in HTML e PDF; lettera di dimissione in Documenti; migrazione `0015`.
- Interfaccia rinnovata (React + Tailwind).
- Integrazione con Orthanc (server DICOM): scheda **Orthanc** in Radiologia con elenco studi, anteprima e import nel flusso di refertazione; migrazione `0016`, variabili `OPENCARE_ORTHANC_*` nel `.env`, script `deploy/setup-orthanc.sh`.
- Script di seed in `deploy/seed/`: `seed_catalogo.py` (183 esami di laboratorio, 293 farmaci) e `seed_radiologia.py` (119 esami di radiologia), idempotenti; uso: `sudo python3 deploy/seed/seed_catalogo.py`.
- Guida all'accesso tramite VPN e alla pagina "serve la VPN": `docs/06-accesso-vpn.md`.
- Client Windows: tasto **Ricarica** in basso a destra (per ricaricare dopo aver attivato WireGuard); `build.bat` controlla che `dist\OpenCareClient.exe` esista e spiega che `build\OpenCareClient\OpenCareClient.pkg` è solo un file temporaneo.
- Pagina "OpenCare è accessibile solo tramite VPN" (`deploy/vpn-required.html`) al posto del 403 di nginx per chi non è nella VPN (HTTP 403, stesso codice).

### Risolto

- Generazione slot dell'ambulatorio: il campo Medico accetta lo username oltre all'ID utente, come già accadeva per il chirurgo in Admissions.
- Accesso via VPN su Oracle: regole `DNAT` in `PREROUTING` per 80 e 443 da
  `wg0` verso l'IP pubblico, così il traffico VPN resta sulla VM e nginx vede
  `10.66.66.x` (prima usciva dal gateway e rientrava con l'IP privato → 403).
  Regole salvate con `netfilter-persistent` e in `PostUp`/`PostDown` di `wg0.conf`.
- Dispositivi WireGuard con tunnel diviso (`AllowedIPs = 10.66.66.0/24,
  IP pubblico del server/32`): con la VPN attiva Internet continua a funzionare
  e nella VPN passa solo il traffico di OpenCare. Prima era `0.0.0.0/0` e senza
  inoltro funzionante restava tutto bloccato.
- Firewall della VM: le regole `ACCEPT` per 80/443 TCP e 51820 UDP vengono
  inserite in cima a `INPUT`, prima del `REJECT` finale delle immagini Oracle;
  prima andavano a `INPUT 6` e con meno di sei regole finivano dopo il `REJECT`.
- Avvisi di `setuptools` durante `pip install -e backend` ("`project.license` as a
  TOML table is deprecated"): `backend/pyproject.toml` usa ora la stringa SPDX
  `license = "AGPL-3.0-or-later"` e richiede `setuptools>=77`.
- Installazione ferma a "Pacchetti di sistema": `apt-get` ora mostra
  l'avanzamento (prima l'output era nascosto), aspetta il rilascio del lucchetto
  di `dpkg` fino a 5 minuti, non pone domande sui file di configurazione e
  chiude con un messaggio chiaro se la rete o i pacchetti falliscono.
- Rotta duplicata `GET /patients/{id}/status/history`: era registrata sia nel
  router pazienti sia in quello di stato, con due modelli di risposta diversi;
  la seconda era irraggiungibile e generava un ID di operazione duplicato in
  OpenAPI. Resta solo quella dei pazienti, usata dall'interfaccia.
- Registrazione di un intervento ADT con il chirurgo indicato come username:
  il valore viene risolto nell'id utente della struttura e un chirurgo
  inesistente risponde `422 adt.surgeon_not_found` invece di un errore interno
  500 per violazione della chiave esterna.

### Aggiunto (installazione)

- Installazione di produzione su Ubuntu (`deploy/`): unit systemd per l'API,
  sito nginx con proxy `/api`, script di installazione per Oracle Cloud con
  TLS opzionale Let's Encrypt e modello di `.env` con percorsi assoluti.
- Sezione del README "Installazione in produzione" con prerequisiti della VM,
  aggiornamento, log e copia dei dati.
- Client desktop Windows (`windows-client/`): finestra WebView2 che apre
  OpenCare, chiede l'indirizzo del server al primo avvio, `build.bat` per
  produrre `OpenCareClient.exe`.
- Installazione con DuckDNS: se il dominio è `*.duckdns.org`, `install.sh`
  chiede il token (input nascosto), aggiorna subito l'IP pubblico e installa un
  cron ogni 5 minuti in `/etc/cron.d/opencare-duckdns` (leggibile solo da root).
  Con un nome più lungo (es. `opencare.mio.duckdns.org`) l'IP viene aggiornato
  sul nome base `mio.duckdns.org`, che DuckDNS usa anche per i nomi sotto di sé.
- Accesso solo da VPN WireGuard: `install.sh` installa `wireguard` e `qrencode`,
  crea `/etc/wireguard/wg0.conf`, attiva `wg-quick@wg0`, limita nginx a
  `10.66.66.0/24` (tranne il rinnovo ACME) e ottiene il certificato con
  `certbot certonly --webroot`; nuovo `deploy/wg-add-client.sh` per aggiungere
  dispositivi con QR. Porte Oracle: TCP 22, TCP 80, UDP 51820.

### Modificato

- Nella struttura di setup `SETUP01` il menu laterale mostra solo
  amministrazione del sistema: gruppi "Amministrazione del sistema" (Strutture,
  Utenti, Ruoli e permessi, Reparti e letti) e "Sicurezza e configurazione"
  (Registro di audit, Sistema e backup, Profilo) al posto di "Area clinica" e
  "Documentazione"; la ricerca pazienti non compare. La pagina Amministrazione
  accetta `?tab=` per aprire direttamente la scheda.

## [0.1.0] - 2026-12-01

Prima istantanea pubblica del gestionale: backend FastAPI + SQLAlchemy su SQLite
con interfaccia React, fasi 0–14 completate.

### Aggiunto

- **Fase 0 — Architettura**: documenti di progetto `docs/01`–`05` (architettura,
  modello dati con diagrammi ER, macchine a stati, ~230 endpoint, 21 ADR).
- **Fase 1 — Nucleo di sicurezza**: cifratura AES-GCM con HKDF e blind index per
  la ricerca, hash Argon2id, sessioni JWT con rotazione e rilevamento del riuso
  dei refresh token, RBAC granulare, catena di audit verificabile,
  break-the-glass con motivo obbligatorio.
- **Fase 2 — Anagrafica pazienti**: creazione e ricerca (SQLite FTS5 trigram),
  rilevamento duplicati con punteggio, fusione reversibile, anonimizzazione.
- **Fase 3 — ADT**: reparti, stanze, letti, ricoveri, trasferimenti, dimissioni
  e annullamento della dimissione entro la finestra configurata.
- **Fase 4 — Pronto Soccorso**: accettazione, triage a cinque codici, percorsi
  di visita e trattamento, OBI, boarding, chiusura con esito.
- **Fase 5 — Refertazione**: versioni immutabili dopo la firma, validazione,
  firma, PDF deterministico, addendum, consegne.
- **Fase 6 — Documenti e modulistica**: modelli Jinja2 versionati, protocollo,
  firme grafometriche, rettifica immutabile, verifica degli hash.
- **Fase 7 — Burocrazia**: protocollo, flussi SDO e PS, notifiche, archivio,
  conservazione e retention.
- **Fase 8 — Stato generale**: tabellone, "dov'è ora" del paziente, eventi,
  storico.
- **Fase 9 — Ambulatorio**: agenda, prenotazioni, coda, visite, prescrizioni.
- **Fase 10 — Laboratorio e diagnostica**: richieste, risultati, serie, imaging.
- **Fase 11 — Farmacia e magazzino**: lotti, movimenti, giacenze, soglie, kit.
- **Fase 12 — Materno-infantile**: gravidanza, parto, neonati, vaccinazioni.
- **Fase 13 — Fatturazione e cassa**: listini, conti, ticket, fatture, esenzioni.
- **Fase 14 — Statistiche e amministrazione**: indicatori con export CSV/PDF,
  configurazione di struttura e parametri, ruoli e permessi, backup cifrati e
  ripristino da CLI, informazioni di sistema.
- **Strutture (multi-struttura)**: codice struttura obbligatorio al login,
  struttura di setup `SETUP01` ("Admin Setup") riservata alla creazione di nuove
  strutture, primo account `admin` con password temporanea per ogni struttura,
  username univoco per struttura, nome della struttura nella barra del titolo e
  nel menu. Migrazione `0014_structures`.
- **Interfaccia web**: SPA React 18 + Vite + Tailwind con pagine per tutti i
  moduli, tema grafico dedicato, gestione sessioni e download di PDF/CSV.
- **Strumenti**: CLI `opencare` (`gen-key`, `init-db`, `seed`, `verify-audit`,
  `restore-backup`), benchmark della ricerca pazienti, 155 test pytest,
  configurazione ruff.

### Sicurezza

- Chiave maestra solo in `.env` (mai versionata), cifratura dei dati sensibili,
  cookie di refresh `Secure` forzato in produzione, controllo `Origin` sulle
  mutazioni, blocco temporaneo dopo tentativi di login falliti.
- Audit append-only con catena di hash: `verify-audit` rileva manomissioni.

### Note

- Licenza AGPL-3.0-or-later (vedi `LICENSE`).
- I dati clinici non sono ancora partizionati per struttura: la separazione
  attuale riguarda utenti, ruoli e accessi.

[Non rilasciato]: https://gitlab.com/opencare-group/opencare/-/compare?from=v0.2.0&to=main
[0.2.0]: https://gitlab.com/opencare-group/opencare/-/compare/v0.1.0...v0.2.0
[0.1.0]: https://gitlab.com/opencare-group/opencare/-/tags
