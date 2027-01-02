# OpenCare in produzione

Runbook per installare, aggiornare e gestire OpenCare su una VM Ubuntu (Oracle
Cloud o altro provider). Riferimenti: [`README.md`](README.md),
[`deploy/`](deploy), [`docs/01-architecture.md`](docs/01-architecture.md).

## 1. Architettura di esercizio

```
browser ──HTTPS:443──> nginx ──/api/──> uvicorn 127.0.0.1:8000 ──> SQLite
                          └── file statici (frontend/dist)          /opt/opencare/data
```

- **nginx**: termina TLS, serve la build statica di Vite, inoltra `/api/` all'API.
- **uvicorn** (systemd `opencare-api`): un solo processo. SQLite serializza le
  scritture, quindi più worker non aumentano la capacità e complicano i backup.
- **SQLite** in `/opt/opencare/data/opencare.db` (journal WAL) e artefatti
  (PDF firmati, backup) in `/opt/opencare/data/artifacts`.
- **Chiave maestra** in `/opt/opencare/.env`: senza di essa i dati cifrati sono
  illeggibili. Non esiste un default e non va persa.

Percorsi fissi usati da unit e script:

| Cosa | Percorso |
|------|----------|
| Codice | `/opt/opencare` |
| Venv | `/opt/opencare/backend/.venv` |
| Configurazione | `/opt/opencare/.env` (permessi `600`, proprietario `opencare`) |
| Database e artefatti | `/opt/opencare/data` |
| Build web | `/opt/opencare/frontend/dist` |
| Unit systemd | `/etc/systemd/system/opencare-api.service` |
| Sito nginx | `/etc/nginx/sites-available/opencare` |

## 2. Prerequisiti

### 2.1 Macchina

- Ubuntu 24.04 LTS (Python 3.12 nei repository). Su 22.04 serve il PPA
  `deadsnakes` per Python 3.12: non è supportato dallo script di installazione.
- Minimo: 1 OCPU / 1 GB RAM / 20 GB disco. Consigliato per un presidio reale:
  2 OCPU / 4 GB RAM e disco con snapshot giornalieri.
- Fuso orario della VM su `Europe/Rome` (`sudo timedatectl set-timezone Europe/Rome`)
  per allineare i timestamp nei log; il database registra comunque UTC.

### 2.2 Rete (Oracle Cloud) e VPN

OpenCare risponde **solo dall'interno della VPN WireGuard** (rete
`10.66.66.0/24`). Da internet nginx serve soltanto il percorso di rinnovo del
certificato Let's Encrypt e il **portale VPN** `/vpn` (pagina statica più le API
`/api/v1/vpn/login` e `/api/v1/vpn/config`, che richiedono nome utente e
password di OpenCare). Il portale mostra a ogni utente il QR e il file `.conf`
del proprio dispositivo, con lo stesso nome del suo utente OpenCare.

**Porte da aprire nella Security List (ingress):**

| Protocollo | Porta | Da dove | A cosa serve |
|---|---|---|---|
| TCP | 22 | solo il tuo IP | SSH e amministrazione |
| TCP | 80 | `0.0.0.0/0` | rinnovo del certificato Let's Encrypt |
| TCP | 443 | `0.0.0.0/0` | portale VPN `/vpn` (HTTPS) |
| UDP | 51820 | `0.0.0.0/0` | tunnel WireGuard |

L'egress resta aperto (serve per DuckDNS, Let's Encrypt, pacchetti e
aggiornamenti).

1. **Firewall della VM**: le immagini Oracle hanno regole `iptables` con `REJECT`
   finale. `install.sh` inserisce 80/443 TCP e 51820 UDP in cima alla catena
   `INPUT` (prima del `REJECT`) e salva le regole con `netfilter-persistent` se
   presente.
2. **WireGuard**: `install.sh` installa `wireguard`, genera le chiavi, crea
   `/etc/wireguard/wg0.conf` (server `10.66.66.1`, MASQUERADE verso l'interfaccia
   della VM) e attiva `wg-quick@wg0`. I dispositivi si aggiungono con
   `sudo ./deploy/wg-add-client.sh NOME`, che stampa file e QR per l'app
   WireGuard (Windows, Android, iOS) e pubblica il file anche nel portale
   `/vpn` per l'utente con lo stesso nome. I dispositivi nascono con il **tunnel
   diviso**: `AllowedIPs = 10.66.66.0/24, <IP pubblico del server>/32`, quindi
   nella VPN passa solo il traffico di OpenCare e il resto di Internet resta
   diretto. Per mandare tutto nella VPN basta cambiare quella riga in
   `AllowedIPs = 0.0.0.0/0`: il server ha già `ip_forward` e `MASQUERADE`.
   Se con la VPN attiva OpenCare dà ancora `403` e Internet non va, il tunnel
   non passa: controlla `sudo wg show` (deve mostrare `latest handshake` e
   traffico) e che UDP 51820 sia in cima a `INPUT` prima del `REJECT`.
3. **Accesso VPN all'IP pubblico (Oracle)**: su Oracle l'IP pubblico non sta
   sulla scheda di rete della VM. Senza correzione il traffico VPN verso il
   dominio esce dal gateway e rientra con sorgente l'IP privato: nginx lo
   rifiuta con `403`. `install.sh` aggiunge due regole `DNAT` in `PREROUTING`
   (porte 80 e 443 da `wg0` verso `134.98.128.230` → `10.66.66.1`), le salva
   con `netfilter-persistent` e le mette in `PostUp`/`PostDown` di `wg0.conf`.
   Verifica: `sudo iptables -t nat -S PREROUTING | grep DNAT`.
3. **IP pubblico**: è diverso dall'indirizzo dell'interfaccia rete
   (`hostname -I`). Con un dominio serve un record DNS `A` verso l'IP pubblico
   (con DuckDNS lo aggiorna `install.sh`). Con DuckDNS si può usare anche un
   nome più lungo, per esempio `opencare.mionome.duckdns.org`: DuckDNS lo
   risolve con lo stesso record di `mionome.duckdns.org` (wildcard), che deve
   già esistere nell'account. `install.sh` aggiorna l'IP di `mionome.duckdns.org`.

### 2.3 HTTPS obbligatorio

In produzione (`OPENCARE_ENVIRONMENT=production`) il cookie di refresh è sempre
`Secure`: su HTTP il browser lo scarta e la sessione non sopravvive al
ricaricamento della pagina. L'installazione definitiva va fatta con dominio ed
email per ottenere il certificato Let's Encrypt.

## 3. Installazione

```bash
sudo mkdir -p /opt/opencare && sudo chown ubuntu:ubuntu /opt/opencare
git clone https://github.com/opencare-hms/opencare.git /opt/opencare
cd /opt/opencare
./deploy/install.sh
```

`install.sh` pone cinque domande e fa il resto: dominio (vuoto = solo HTTP),
email per Let's Encrypt, utente amministratore (default `admin`), password
(vuoto = la genera lui) e nome del primo dispositivo VPN (default `admin`).
Chiede `sudo` da solo. È ripetibile: rilanciato, aggiorna dipendenze, schema e
servizi senza rigenerare chiave, database e VPN.

Chi preferisce non digitare nulla può anche usare il doppio clic: in Files
attivare *Preferenze → File di testo eseguibili → Esegui* e fare doppio clic su
`deploy/install.sh`.

Lo script esegue, in ordine:

1. installa `python3.12-venv`, `nginx`, `nodejs`, `npm`, `git`, `sqlite3`,
   `wireguard`, `qrencode` (e `certbot` se è indicato un dominio);
2. crea l'utente di servizio `opencare` e prepara `/opt/opencare/data`;
3. crea il venv e installa il backend (`pip install -e backend`);
4. genera `/opt/opencare/.env` dal modello `deploy/env.production.example`, con
   chiave maestra nuova e origine ammessa calcolata (HTTPS + dominio, oppure
   HTTP + primo IP dell'interfaccia). Se `.env` esiste non lo tocca;
5. applica le migrazioni (`opencare.cli init-db`) e crea ruoli, reparti,
   struttura `SETUP01` e utente `admin` (`opencare.cli seed`), stampando la
   password temporanea;
6. compila il frontend (`npm ci && npm run build`);
7. installa e avvia `opencare-api.service`;
8. apre 80/443 TCP e 51820 UDP nel firewall della VM, crea la VPN WireGuard
   (`wg0`, server `10.66.66.1`), aggiunge il primo dispositivo e pubblica i
   `.conf` in `/opt/opencare/data/vpn-clients` per il portale `/vpn`;
9. installa il sito nginx con accesso consentito solo da `10.66.66.0/24`
   (eccezioni: percorso ACME per il rinnovo e portale `/vpn` con le sue API);
10. ottiene il certificato con `certbot certonly --webroot` e aggiunge il blocco
    HTTPS;
11. verifica `GET /api/v1/health` sull'API locale.

Al termine: attivare il tunnel WireGuard sul dispositivo, aprire
`https://<dominio>`, codice struttura `SETUP01`, utente `admin`, password
temporanea stampata dallo script, e cambiarla subito (il primo accesso la
impone). Senza tunnel il sito non risponde. Per scaricare la configurazione su
un altro dispositivo si può usare `https://<dominio>/vpn` da qualsiasi browser
(anche senza VPN) con nome utente e password di OpenCare.

### 3.0 Let's Encrypt passo passo (se l'installazione è già su HTTP)

Serve un nome dominio che punti alla VM: Let's Encrypt non emette certificati per
un indirizzo IP nudo.

1. **DNS** — nel pannello del registrar crea un record `A`: nome `opencare`
   (o `@` per il dominio nudo), valore **l'IP pubblico** della VM. Attendi da
   pochi minuti a qualche ora. Verifica da un altro computer:
   `ping opencare.example.org` deve mostrare quell'IP.
2. **Porte** — nella Security List della VCN la porta 80 TCP da `0.0.0.0/0`
   deve essere aperta (la 443 non serve: il traffico passa dal tunnel). Sulla VM
   `sudo iptables -S INPUT | head` deve mostrare le regole `ACCEPT` per la 80
   **prima** della regola `REJECT`; da un altro computer
   `curl -I http://opencare.example.org/.well-known/acme-challenge/x` deve
   rispondere `404` (non un timeout).
3. **Certificato** — dalla radice del progetto:
   ```bash
   ./deploy/install.sh      # rispondi con dominio ed email
   ```
   oppure, senza rilanciare l'installer:
   ```bash
   sudo certbot --nginx -d opencare.example.org \
        --non-interactive --agree-tos -m admin@example.org --redirect
   ```
4. **Origine** — il browser invierà `Origin: https://opencare.example.org`: deve
   essere in `OPENCARE_ALLOWED_ORIGINS` del `.env`. `install.sh` lo aggiorna da
   solo; con `certbot` manuale modifica la riga e poi
   `sudo systemctl restart opencare-api`.
5. **Verifica** — apri `https://opencare.example.org`: lucchetto valido e
   redirect da `http://`. `sudo certbot renew --dry-run` deve concludersi senza
   errori (il rinnovo automatico è gestito dal timer systemd di certbot).

Errori tipici: `DNS problem: NXDOMAIN` = record non ancora propagato o nome
sbagliato; `Timeout during connect` o `Error getting validation data` = porta 80
chiusa da Security List o da iptables (controlla che l'`ACCEPT` sia **prima**
del `REJECT`); `too many failed authorizations` = limite di Let's Encrypt,
attendere un'ora.

### 3.1 Installazione senza dominio (solo prova)

Rispondendo vuoto alla domanda sul dominio si configura solo HTTP. Serve solo
per una verifica preliminare: la sessione non persiste al reload. Quando il DNS
è pronto si rilancia `./deploy/install.sh` con il dominio: lo script ottiene il
certificato, attiva il redirect e aggiorna l'origine ammessa.

## 4. Configurazione (`/opt/opencare/.env`)

| Variabile | Produzione | Note |
|-----------|-----------|------|
| `OPENCARE_ENVIRONMENT` | `production` | attiva cookie `Secure` e disattiva `/docs` |
| `OPENCARE_MASTER_KEY` | base64 di 32 byte | generata dallo script; da conservare |
| `OPENCARE_DATABASE_URL` | `sqlite+aiosqlite:////opt/opencare/data/opencare.db` | percorso assoluto |
| `OPENCARE_ARTIFACT_DIR` | `/opt/opencare/data/artifacts` | PDF e backup |
| `OPENCARE_ALLOWED_ORIGINS` | `["https://<dominio>"]` | mutazioni con `Origin` diverso → 403 |
| `OPENCARE_DOCS_ENABLED` | `false` | in produzione la documentazione è comunque spenta |
| `OPENCARE_ORGANIZATION_NAME` / `_LEGAL_NAME` | intestazione struttura | mostrati in interfaccia |
| `OPENCARE_ORTHANC_URL` | `http://127.0.0.1:8042` | vuoto = scheda Orthanc disattivata |
| `OPENCARE_ORTHANC_USERNAME` / `_PASSWORD` | credenziali di `/etc/orthanc/credentials.json` | usate dal backend, mai dal browser |
| `OPENCARE_VPN_CLIENT_DIR` | `/opt/opencare/data/vpn-clients` | cartella dei `.conf` serviti dal portale `/vpn` (default corretto) |

Dopo ogni modifica al `.env`: `sudo systemctl restart opencare-api`.

### Server DICOM Orthanc

Orthanc (pacchetto Ubuntu `orthanc`) riceve gli esami DICOM sulla porta
`11112` via VPN (`10.66.66.0/24`, AET `OPENCARE`). L'HTTP `8042` ascolta solo
in locale: il backend OpenCare ci parla per elencare gli studi, mostrarne
l'anteprima e importarli. Nel menu Radiologia la scheda **Orthanc** elenca gli
studi presenti sul server; con **Importa** si sceglie il paziente e la voce del
nomenclatore e lo studio entra come esame eseguito, pronto per la
refertazione. Dopo la firma il referto compare anche in **Referti**.

Per la configurazione di Orthanc: utente e password vanno in
`/etc/orthanc/credentials.json` (non in `orthanc.json`, che il pacchetto
unisce agli altri file della cartella), `StorageDirectory` in
`/var/lib/orthanc/db` e limite `MaximumStorageSize` in MB. Con 1 GB di RAM
serve lo swap (almeno 2 GB).

Dopo l'aggiunta delle variabili nel `.env` e la migrazione
(`alembic upgrade head`), riavviare `opencare-api`.

Se cambia l'indirizzo con cui si accede (nuovo dominio, IP), aggiornare
`OPENCARE_ALLOWED_ORIGINS`, altrimenti login e mutazioni rispondono
`403 auth.origin_forbidden`.

## 5. Esercizio quotidiano

```bash
./deploy/run.sh            # avvia (o avvia se fermo) e stampa l'indirizzo
./deploy/run.sh status     # stato dei servizi e salute dell'API
./deploy/run.sh logs       # log dell'API in tempo reale (Ctrl+C per uscire)
./deploy/run.sh restart    # dopo una modifica al codice o al .env
./deploy/run.sh stop       # ferma API e nginx
```

In alternativa i comandi systemd equivalenti:

```bash
systemctl status opencare-api
journalctl -u opencare-api -f
journalctl -u opencare-api --since "1 hour ago" | grep -i error
systemctl status nginx
sudo nginx -t
```

- **Salute API**: `curl -fsS http://127.0.0.1:8000/api/v1/health`
- **Catena di audit**: `cd /opt/opencare && sudo -u opencare backend/.venv/bin/python -m opencare.cli verify-audit`
- **Spazio disco**: `df -h /opt/opencare` (i PDF firmati e i backup crescono).

## 6. Backup e ripristino

Cosa copiare:

1. `/opt/opencare/.env` — contiene la chiave maestra: senza di essa il database è
   inutilizzabile.
2. `/opt/opencare/data/` — database, artefatti, backup interni.

Backup consistente con il servizio attivo (SQLite WAL, nessun downtime):

```bash
sudo -u opencare bash -c '
  sqlite3 /opt/opencare/data/opencare.db ".backup /opt/opencare/data/opencare.db.bak"
'
sudo tar -C /opt/opencare -czf /var/backups/opencare-$(date +%F).tar.gz .env data
```

(Se `sqlite3` non è installato: `sudo apt-get install -y sqlite3`.)

Ripristino, a servizio fermo:

```bash
sudo systemctl stop opencare-api
sudo -u opencare cp /var/backups/opencare.db.bak /opt/opencare/data/opencare.db
sudo systemctl start opencare-api
```

L'app produce anche backup cifrati interni (`POST /api/v1/admin/backup`) che si
ripristinano con `backend/.venv/bin/python -m opencare.cli restore-backup --id <id>`
a servizio fermo. Verificare periodicamente che un ripristino funzioni: un
backup mai provato non è un backup.

## 7. Aggiornamento

```bash
cd /opt/opencare
sudo -u opencare git pull
sudo -u opencare backend/.venv/bin/python -m pip install -e "backend"
sudo -u opencare backend/.venv/bin/python -m opencare.cli init-db
sudo -u opencare backend/.venv/bin/python -m opencare.cli seed --admin-username admin
sudo -u opencare bash -c "cd /opt/opencare/frontend && npm ci && npm run build"
sudo systemctl restart opencare-api
curl -fsS http://127.0.0.1:8000/api/v1/health
```

- `init-db` è idempotente: applica solo le migrazioni mancanti.
- `seed` è idempotente: aggiunge i permessi nuovi e li assegna ai ruoli di
  sistema (compreso `admin`). Non cambia la password dell'admin esistente.
- Il riavvio dell'API costa pochi secondi; nginx continua a servire l'interfaccia
  e le richieste falliscono solo durante il riavvio.
- Dopo l'aggiornamento che introduce il portale `/vpn`, rilancia anche
  `sudo ./deploy/install.sh` (è ripetibile: risponde con gli stessi valori)
  per riscrivere la configurazione nginx con le sezioni pubbliche e pubblicare
  i file dei dispositivi in `data/vpn-clients`. Apri TCP 443 nella Security
  List se non è già aperta.
- Prima di aggiornare, fare un backup (§6) e leggere `CHANGELOG.md`.

## 8. Sicurezza

- `admin` è solo per la configurazione: creare utenti nominali con i ruoli
  necessari (Amministrazione → Utenti) e disattivare gli account non usati.
- `OPENCARE_PASSWORD_MIN_LENGTH=12`, blocco dopo 5 tentativi per 5 minuti,
  refresh token ruotati con rilevamento del riuso: non allentare questi valori.
- Il break-the-glass richiede un motivo lungo almeno 30 caratteri ed è tracciato.
- L'audit è append-only con catena di hash: `verify-audit` va eseguito
  periodicamente e conservato il risultato.
- Non esporre mai la porta 8000: deve restare in ascolto su `127.0.0.1`.
- SSH: solo chiave, `PasswordAuthentication no`, accesso ristretto all'IP
  dell'amministratore nella Security List.
- Conservare copia offline della chiave maestra in un posto sicuro (non su una
  macchina raggiungibile dal server).

## 9. Limiti noti

- **SQLite**: adatto a un presidio singolo e a poche decine di utenti
  concorrenti. Non è pensato per più istanze dell'API sullo stesso database.
- **Multi-struttura parziale**: strutture, utenti, ruoli e accessi sono separati;
  pazienti e dati clinici non sono ancora partizionati per struttura.
- **Nessun servizio di posta**: notifiche e comunicazioni restano nel sistema.
- **Log applicativi** su stdout (`journalctl`): nessuna rotazione su file da
  gestire, ma nessun log centralizzato.

## 10. Problemi frequenti

| Sintomo | Causa | Rimedio |
|---------|-------|---------|
| 502 Bad Gateway | API ferma o in errore | `systemctl status opencare-api`, `journalctl -u opencare-api -n 50` |
| Login ok ma sessione persa al reload | HTTP senza TLS | installare il certificato (§3) |
| `403 auth.origin_forbidden` | origine non in `OPENCARE_ALLOWED_ORIGINS` | aggiornare `.env` e riavviare l'API |
| Pagina bianca / rotte interne 404 | build assente o nginx senza `try_files` | `npm run build`, `sudo nginx -t` |
| `500` su una scrittura | vincolo del database | controllare i log: l'API registra stack e `request_id`; riportare nel ticket con l'ora |
| `Permission denied` su `data/` | proprietario errato dopo un ripristino | `sudo chown -R opencare:opencare /opt/opencare/data` |
| Certificato non rinnovato | `certbot` timer disabilitato | `sudo systemctl status certbot.timer`, `sudo certbot renew --dry-run` |
| Certbot: `Timeout` / `Error getting validation data` sulla 80 | Security List o iptables | aprire TCP 80 in Oracle; `sudo iptables -S INPUT \| head` deve mostrare `ACCEPT ... dpt:80` prima del `REJECT` |

## 11. Checklist di go-live

- [ ] VM Ubuntu 24.04 aggiornata (`apt upgrade`), timezone `Europe/Rome`
- [ ] Security List: 22 dal proprio IP, 80 TCP da `0.0.0.0/0`, 51820 UDP da `0.0.0.0/0`
- [ ] DNS `A` punta all'IP pubblico; certificato Let's Encrypt attivo e redirect HTTPS
- [ ] `.env` con `ENVIRONMENT=production`, origine corretta, permessi `600`
- [ ] Chiave maestra copiata in luogo sicuro
- [ ] Password di `admin` cambiata; utenti nominali creati; account di test rimossi
- [ ] `verify-audit` eseguito con esito positivo
- [ ] Backup schedulato e **ripristino provato** su una copia
- [ ] `journalctl -u opencare-api` senza errori dopo una sessione di prova
- [ ] Prova completa dei flussi: paziente → ricovero → referto → documento →
      dimissione, più pronto soccorso, laboratorio, radiologia e cassa

## 12. Verifica prima della messa in servizio

Sulla VM, dall'installazione appena fatta:

```bash
cd /opt/opencare/backend
.venv/bin/python -m pytest -q                 # 165 test, circa 5 minuti
.venv/bin/python -m ruff check opencare tests migrations
cd /opt/opencare/frontend && npm run build
```

La suite copre i flussi completi di ogni modulo (anagrafica, ADT, pronto
soccorso, referti, documenti, protocollo e flussi, laboratorio, radiologia,
ambulatorio, farmacia, materno-infantile, cassa, statistiche, amministrazione,
strutture, audit e permessi). Con `coverage run -m pytest` la copertura misurata
dei router API è del 75% delle righe; le righe non coperte sono quasi tutte
rami di errore (400/409) e validazioni, non azioni principali.

Oltre alla suite, in fase di sviluppo sono state provate via HTTP, su un
database temporaneo, le azioni che i test non toccavano: esenzioni e convenzioni,
listini, ticket, incasso e chiusura conto, fattura e ricevuta PDF, sessioni di
cassa, notifiche, scadenze di conformità, archivio con tag, regole e\nesecuzione di conservazione, flussi SDO (creazione, validazione, download,
chiusura), sequenze di protocollo, backup amministrativi, farmacia (fornitori,
articoli, lotti, movimenti, soglie, kit di emergenza) e catalogo di laboratorio
con intervalli di riferimento. Tutte hanno risposto come atteso dopo la
correzione dei vincoli di payload.

Prima del go-live è comunque obbligatoria una prova manuale dei flussi
principali dall'interfaccia (§11), con un utente per ruolo e non con `admin`.
