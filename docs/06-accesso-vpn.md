# 06 — Accesso al sito tramite VPN (pagina "serve la VPN")

OpenCare non è un sito pubblico. Si apre solo dai dispositivi collegati alla
VPN WireGuard dell'ospedale (`10.66.66.0/24`). Chi prova ad aprire
`https://opencare.e44vps.duckdns.org` senza VPN vede una pagina bianca con il
titolo **"OpenCare - serve la VPN"** (codice HTTP 403): il server risponde, ma
rifiuta la connessione perché non arriva dalla rete VPN. Non è un guasto del
sito e non serve cambiare la password o il browser.

La pagina di errore si trova in `deploy/vpn-required.html` ed è servita da
nginx (`deploy/nginx-opencare.conf`, blocco `error_page 403`). Il file viene
copiato in `/etc/nginx/opencare/vpn-required.html` da `deploy/install.sh`.

## Come scaricare la configurazione (portale `/vpn`)

Ogni utente può prendere da solo il file del proprio dispositivo:

1. Apri `https://opencare.e44vps.duckdns.org/vpn` da qualsiasi browser, anche
   senza VPN.
2. Inserisci il tuo **nome utente** e la **password** di OpenCare (senza codice
   struttura e senza codice monouso).
3. Compare il **codice QR** e il pulsante **Scarica file .conf**.

Il dispositivo VPN ha lo stesso nome del tuo utente OpenCare: se compare
«Dispositivo non trovato», l'amministratore lo crea sulla VM con
`sudo ./deploy/wg-add-client.sh <nome utente>`.
La pagina mostra solo il proprio file: non si vedono i dispositivi degli altri.

## Cosa fare sul computer (Windows, una volta sola)

1. Installa **WireGuard** dal sito ufficiale: <https://www.wireguard.com/install/>
2. Apri il file `.conf` scaricato dal portale `/vpn` (oppure quello consegnato
   dall'amministratore con `deploy/wg-add-client.sh`).
3. In WireGuard fai clic su **Importa tunnel da file** e scegli quel `.conf`.
4. Attiva l'interruttore del tunnel: diventa verde/blu e compare "Connesso".
5. Apri il browser su `https://opencare.e44vps.duckdns.org` (o usa il client
   Windows OpenCare e premi **Ricarica** in basso a destra).

Il tunnel è **diviso**: nella VPN passa solo il traffico di OpenCare
(`10.66.66.0/24` e l'IP del server), quindi Internet continua a funzionare
normalmente.

## Se compare ancora la pagina "serve la VPN"

Controlla in questo ordine:

- **Tunnel attivo**: l'interruttore di WireGuard è su "Connesso"? Dopo un
  riavvio del PC o un cambio di rete (Wi-Fi → hotspot) il tunnel può restare
  spento.
- **Indirizzo giusto**: apri esattamente `https://opencare.e44vps.duckdns.org`
  (con `https://`), non un indirizzo IP o un segnalibro vecchio.
- **Dispositivo ancora valido**: sulla VM il dispositivo è elencato?

  ```bash
  sudo wg show
  ```

  Se manca, l'amministratore lo crea con
  `sudo deploy/wg-add-client.sh <nome utente>` e il file compare nel portale
  `/vpn`.
- **Indirizzi VPN esauriti**: il comando precedente lo segnala; contattare
  l'amministratore.
- **Prova dalla VPN**: dal PC collegato alla VPN, in PowerShell:

  ```powershell
  Test-NetConnection 10.66.66.1 -Port 443
  ```

  `TcpTestSucceeded : True` significa che la VPN funziona e il problema è nel
  browser (cache, proxy aziendale, URL sbagliato). `False` significa che la
  VPN non è attiva o il server è fermo.

## Cosa non fare

- Non disattivare il firewall della VM e non aprire nginx a tutti: il sito
  resta raggiungibile solo dalla VPN; da internet sono pubblici soltanto il
  portale `/vpn` (pagina e API `/api/v1/vpn/`) e il rinnovo del certificato.
- Non condividere il proprio file `.conf` con altri: ogni dispositivo ha le sue
  chiavi. Per un nuovo dispositivo chiedere all'amministratore di generarne uno.

## Comandi utili sulla VM

```bash
sudo wg show                         # tunnel attivi e dispositivi
sudo systemctl status wg-quick@wg0   # stato della VPN
sudo nginx -t && sudo systemctl reload nginx
curl -k https://127.0.0.1/ -I       # il sito risponde in locale (da VPN usa il dominio)
```
