#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Installer di OpenCare per Ubuntu 24.04 (Oracle Cloud o qualsiasi VM).
# Fa tutto da solo: pacchetti, utente di servizio, ambiente Python, .env con
# chiave maestra, database, interfaccia web, servizi, firewall e, se indichi un
# dominio, anche il certificato Let's Encrypt con redirect a HTTPS.
#
# Si può eseguire così:
#   ./deploy/install.sh            (chiede sudo se serve)
#   sudo ./deploy/install.sh
# Oppure con doppio clic, impostando "Esegui" per i file di testo eseguibili.
#
# È ripetibile: se lo lanci di nuovo aggiorna codice, dipendenze e servizi senza
# rigenerare la chiave maestra né il database.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
APP_USER="opencare"
ENV_FILE="$APP_DIR/.env"

say() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
ok() { printf '   \033[32m%s\033[0m\n' "$*"; }
warn() { printf '   \033[33m%s\033[0m\n' "$*"; }
die() { printf '\n\033[31mERRORE: %s\033[0m\n' "$*" >&2; exit 1; }

# Doppio clic su Ubuntu: il file manager può avviare lo script senza terminale.
# In quel caso lo riapriamo in una finestra, dove le domande e sudo funzionano.
if [ ! -t 0 ] && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    for term in x-terminal-emulator gnome-terminal konsole xfce4-terminal xterm; do
        command -v "$term" >/dev/null 2>&1 || continue
        case "$term" in
            gnome-terminal) exec "$term" -- bash -c 'bash "$@"' bash "$0" "$@" ;;
            *) exec "$term" -e bash -c 'bash "$@"' bash "$0" "$@" ;;
        esac
    done
    die "apri un terminale ed esegui: sudo $0"
fi

# Chiede i privilegi di amministratore e continua con sudo.
if [ "$(id -u)" -ne 0 ]; then
    printf 'Servono i privilegi di amministratore: chiedo la password.\n'
    exec sudo bash "$0" "$@"
fi

# Avviato da solo (file copiato sulla macchina): scarica il progetto in /opt.
if [ ! -f "$APP_DIR/backend/pyproject.toml" ]; then
    printf 'Non trovo il codice di OpenCare accanto allo script: lo scarico da GitHub in /opt/opencare.\n'
    apt-get update -qq
    apt-get install -y -qq curl ca-certificates tar >/dev/null
    mkdir -p /opt/opencare
    curl -fsSL https://github.com/opencare-hms/opencare/archive/refs/heads/main.tar.gz \
        | tar -xz -C /opt/opencare --strip-components=1 \
        || die "download non riuscito: controlla la connessione della macchina"
    exec bash /opt/opencare/deploy/install.sh "$@"
fi

# I servizi non possono leggere /home (ProtectHome) e nginx non attraversa la
# cartella personale: se lo script è stato scompattato lì, lo copio in /opt.
case "$APP_DIR" in
    /home/*)
        printf 'La cartella %s è dentro /home: la copio in /opt/opencare e continuo da lì.\n' "$APP_DIR"
        mkdir -p /opt/opencare
        tar -C "$APP_DIR" --exclude=node_modules --exclude=.venv --exclude=data \
            --exclude=.env -cf - . | tar -C /opt/opencare -xf -
        exec bash /opt/opencare/deploy/install.sh "$@"
        ;;
esac

say "Benvenuto nell'installazione di OpenCare"
printf '   Cartella del programma: %s\n' "$APP_DIR"
printf '   Premi Invio per accettare il valore tra parentesi quadre.\n\n'

DOMAIN=""
EMAIL=""
read -r -p "Dominio del sito (es. opencare.example.org, vuoto = solo HTTP): " DOMAIN </dev/tty
DOMAIN="${DOMAIN#http://}"
DOMAIN="${DOMAIN#https://}"
DOMAIN="${DOMAIN%/}"
if [ -n "$DOMAIN" ]; then
    read -r -p "Email per Let's Encrypt (serve per il certificato): " EMAIL </dev/tty
    [ -n "$EMAIL" ] || die "con un dominio serve anche l'email per Let's Encrypt"
    warn "Prima di continuare il dominio deve già puntare a questa macchina (record A)."
fi

# DuckDNS: con i nomi *.duckdns.org l'IP si aggiorna dal token dell'account.
DUCKDNS_SUB=""
DUCKDNS_TOKEN=""
case "$DOMAIN" in
    *.duckdns.org)
        # DuckDNS aggiorna solo il nome registrato, cioè la parte subito prima
        # di .duckdns.org. Un nome più lungo (es. opencare.mio.duckdns.org) usa
        # lo stesso record per wildcard: l'IP si aggiorna su mio.duckdns.org.
        DUCKDNS_SUB="${DOMAIN%.duckdns.org}"
        DUCKDNS_BASE="${DUCKDNS_SUB##*.}"
        if [ "$DUCKDNS_BASE" != "$DUCKDNS_SUB" ]; then
            printf '\nDuckDNS: %s risolve come %s.duckdns.org (wildcard), quindi aggiorno\n' "$DOMAIN" "$DUCKDNS_BASE"
            printf "l'IP di %s.duckdns.org: quel nome deve già esistere sul tuo account.\n" "$DUCKDNS_BASE"
            DUCKDNS_SUB="$DUCKDNS_BASE"
        fi
        printf '\nDuckDNS: per %s.duckdns.org serve il token del tuo account (lo trovi\n' "$DUCKDNS_SUB"
        printf 'nella pagina di duckdns.org dopo la password).\n'
        read -r -s -p "Token DuckDNS (vuoto = aggiorno l'IP a mano dal sito): " DUCKDNS_TOKEN </dev/tty
        printf '\n'
        ;;
esac

ADMIN_USER=""
read -r -p "Nome utente amministratore [admin]: " ADMIN_USER </dev/tty
ADMIN_USER="${ADMIN_USER:-admin}"

ADMIN_PASS=""
read -r -s -p "Password per $ADMIN_USER (vuoto = la genero io): " ADMIN_PASS </dev/tty
printf '\n'
if [ -n "$ADMIN_PASS" ] && [ "${#ADMIN_PASS}" -lt 12 ]; then
    die "la password deve avere almeno 12 caratteri"
fi

WG_DEVICE=""
read -r -p "Nome del primo dispositivo VPN, es. tablet (vuoto = nessuno) [admin]: " WG_DEVICE </dev/tty
WG_DEVICE="${WG_DEVICE:-admin}"

if [ -z "$DOMAIN" ]; then
    warn "Senza dominio il sito funziona, ma il browser scarta il cookie di sessione"
    warn "perché in produzione è sempre Secure: la sessione non resta tra i ricaricamenti."
    read -r -p "Continuo comunque senza HTTPS? [s/N]: " CONFIRM </dev/tty
    case "${CONFIRM:-n}" in
        [sS]*) ;;
        *) die "installazione annullata: rilancia lo script quando hai il dominio" ;;
    esac
fi

# --- pacchetti ------------------------------------------------------------
say "Pacchetti di sistema"
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
APT_OPTS=(-o DPkg::Lock::Timeout=300 -o Dpkg::Options::=--force-confdef
    -o Dpkg::Options::=--force-confold -o Acquire::http::Timeout=30
    -o Acquire::https::Timeout=30 -o Acquire::Retries=2)
printf "   Aggiorno l'elenco dei pacchetti (puo' richiedere un minuto)...\n"
if ! apt-get update -q "${APT_OPTS[@]}"; then
    die "aggiornamento dei pacchetti non riuscito: controlla la connessione a Internet della macchina"
fi
printf "   Installo i pacchetti (puo' richiedere qualche minuto)...\n"
if ! apt-get install -y -q "${APT_OPTS[@]}" python3.12-venv nginx curl ca-certificates \
    nodejs npm git sqlite3 wireguard qrencode; then
    die "installazione dei pacchetti non riuscita: riprova lo script; se un altro aggiornamento e' in corso, attendi qualche minuto"
fi
ok "python3.12, nginx, node, npm, sqlite3, wireguard, qrencode"

if [ -n "$DOMAIN" ]; then
    if ! apt-get install -y -q "${APT_OPTS[@]}" certbot; then
        die "installazione di certbot non riuscita: riprova lo script"
    fi
    ok "certbot"
fi

if [ -n "$DUCKDNS_SUB" ] && [ -n "$DUCKDNS_TOKEN" ]; then
    say "DuckDNS"
    if curl -fsS "https://www.duckdns.org/update?domains=${DUCKDNS_SUB}&token=${DUCKDNS_TOKEN}&ip=" \
        | grep -q '^OK'; then
        ok "indirizzo ${DUCKDNS_SUB}.duckdns.org puntato all'IP pubblico di questa macchina"
    else
        warn "DuckDNS ha rifiutato l'aggiornamento: controlla nome e token"
    fi
    cat > /etc/cron.d/opencare-duckdns <<EOF
SHELL=/bin/sh
*/5 * * * * root curl -fsS "https://www.duckdns.org/update?domains=${DUCKDNS_SUB}&token=${DUCKDNS_TOKEN}&ip=" >/dev/null 2>&1
EOF
    chmod 600 /etc/cron.d/opencare-duckdns
    ok "IP aggiornato ogni 5 minuti (token in /etc/cron.d/opencare-duckdns, solo root)"
    sleep 5
fi

# --- utente e cartelle ----------------------------------------------------
say "Utente di servizio $APP_USER"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
    useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi
mkdir -p "$APP_DIR/data"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 750 "$APP_DIR/data"
ok "cartella dati: $APP_DIR/data"

# --- ambiente python ------------------------------------------------------
say "Ambiente Python e dipendenze"
if [ ! -x "$APP_DIR/backend/.venv/bin/python" ]; then
    sudo -u "$APP_USER" python3.12 -m venv "$APP_DIR/backend/.venv"
fi
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m pip install -q -U pip
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m pip install -q -e "$APP_DIR/backend"
ok "backend installato"

# --- configurazione -------------------------------------------------------
say "Configurazione (.env)"
set_env() {
    python3 - "$ENV_FILE" "$1" "$2" <<'PY'
import re
import sys

path, key, value = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(path, encoding="utf-8").read()
line = f"{key}={value}"
if re.search(rf"^{re.escape(key)}=", text, flags=re.M):
    text = re.sub(rf"^{re.escape(key)}=.*$", lambda _match: line, text, flags=re.M)
else:
    if not text.endswith("\n"):
        text += "\n"
    text += line + "\n"
open(path, "w", encoding="utf-8").write(text)
PY
}

if [ ! -f "$ENV_FILE" ]; then
    cp "$APP_DIR/deploy/env.production.example" "$ENV_FILE"
    KEY="$(sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m opencare.cli gen-key)"
    set_env OPENCARE_MASTER_KEY "$KEY"
    ok "chiave maestra generata"
else
    ok "file .env esistente: conservo chiave e dati"
fi

set_env OPENCARE_ENVIRONMENT production
set_env OPENCARE_DATABASE_URL "sqlite+aiosqlite:///$APP_DIR/data/opencare.db"
set_env OPENCARE_ARTIFACT_DIR "$APP_DIR/data/artifacts"
if [ -n "$DOMAIN" ]; then
    ORIGIN="https://$DOMAIN"
else
    ORIGIN="http://$(hostname -I | awk '{print $1}')"
fi
set_env OPENCARE_ALLOWED_ORIGINS "[\"$ORIGIN\"]"
set_env OPENCARE_DOCS_ENABLED false
chown "$APP_USER:$APP_USER" "$ENV_FILE"
chmod 600 "$ENV_FILE"
ok "origine ammessa: $ORIGIN"

# --- database -------------------------------------------------------------
say "Database: schema e dati iniziali"
(
    cd "$APP_DIR"
    sudo -u "$APP_USER" backend/.venv/bin/python -m opencare.cli init-db
)
GENERATED_PASSWORD=""
if [ -z "$ADMIN_PASS" ]; then
    ADMIN_PASS="$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | cut -c1-16)"
    GENERATED_PASSWORD="$ADMIN_PASS"
fi
(
    cd "$APP_DIR"
    sudo -u "$APP_USER" backend/.venv/bin/python -m opencare.cli seed \
        --admin-username "$ADMIN_USER" --admin-password "$ADMIN_PASS"
)
ok "schema aggiornato e struttura SETUP01 pronta"

# --- interfaccia web ------------------------------------------------------
say "Compilazione dell'interfaccia web"
(
    cd "$APP_DIR/frontend"
    sudo -u "$APP_USER" npm ci --silent
    sudo -u "$APP_USER" npm run build
)
ok "interfaccia compilata in $APP_DIR/frontend/dist"

# --- servizio API ---------------------------------------------------------
say "Servizio systemd"
sed "s|/opt/opencare|$APP_DIR|g" "$APP_DIR/deploy/opencare-api.service" \
    > /etc/systemd/system/opencare-api.service
systemctl daemon-reload
systemctl enable --now opencare-api
ok "opencare-api attivo"

# --- firewall -------------------------------------------------------------
say "Firewall della macchina"
# Le regole vanno in cima alla catena INPUT: le immagini Oracle hanno un
# REJECT finale e un ACCEPT messo dopo non verrebbe mai raggiunto.
for rule in "tcp 80" "tcp 443" "udp 51820"; do
    proto="${rule% *}"
    port="${rule#* }"
    while iptables -C INPUT -p "$proto" --dport "$port" -j ACCEPT 2>/dev/null; do
        iptables -D INPUT -p "$proto" --dport "$port" -j ACCEPT
    done
    iptables -I INPUT 1 -p "$proto" --dport "$port" -j ACCEPT
done
if command -v netfilter-persistent >/dev/null 2>&1; then
    netfilter-persistent save >/dev/null 2>&1 || true
fi
ok "porte 80/443 TCP e 51820 UDP aperte nel firewall della VM"

# --- VPN WireGuard --------------------------------------------------------
say "VPN WireGuard (obbligatoria per usare il sito)"
WG_DIR=/etc/wireguard
WG_PORT=51820
WG_SUBNET=10.66.66.0/24
WG_SERVER=10.66.66.1
install -d -m 700 "$WG_DIR" "$WG_DIR/clients"

if [ ! -f "$WG_DIR/server.key" ]; then
    ( umask 077; wg genkey > "$WG_DIR/server.key"; wg pubkey < "$WG_DIR/server.key" > "$WG_DIR/server.pub" )
    chmod 600 "$WG_DIR/server.key"
    ok "chiavi del server generate"
else
    ok "chiavi del server già presenti"
fi

if [ ! -f "$WG_DIR/wg0.conf" ]; then
    WG_DEV="$(ip -o route show default | awk '{print $5; exit}')"
    [ -n "$WG_DEV" ] || die "interfaccia di rete predefinita non trovata"
    cat > "$WG_DIR/wg0.conf" <<EOF
[Interface]
Address = $WG_SERVER/24
ListenPort = $WG_PORT
PrivateKey = $(cat "$WG_DIR/server.key")
PostUp = sysctl -w net.ipv4.ip_forward=1 >/dev/null; iptables -C FORWARD -i %i -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -i %i -j ACCEPT; iptables -C FORWARD -o %i -j ACCEPT 2>/dev/null || iptables -I FORWARD 1 -o %i -j ACCEPT; iptables -t nat -C POSTROUTING -s $WG_SUBNET -o $WG_DEV -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -s $WG_SUBNET -o $WG_DEV -j MASQUERADE
PostDown = iptables -D FORWARD -i %i -j ACCEPT 2>/dev/null || true; iptables -D FORWARD -o %i -j ACCEPT 2>/dev/null || true; iptables -t nat -D POSTROUTING -s $WG_SUBNET -o $WG_DEV -j MASQUERADE 2>/dev/null || true
EOF
    chmod 600 "$WG_DIR/wg0.conf"
    printf 'net.ipv4.ip_forward=1\n' > /etc/sysctl.d/99-opencare-wireguard.conf
    sysctl -q -p /etc/sysctl.d/99-opencare-wireguard.conf
    ok "wg0.conf creato (UDP $WG_PORT, rete $WG_SUBNET)"
else
    ok "wg0.conf esistente: conservo chiavi e dispositivi"
fi

# Su Oracle l'IP pubblico non sta sulla scheda di rete della VM: senza questa
# regola il traffico VPN verso il dominio esce dal gateway e rientra con
# sorgente l'IP privato, e nginx lo rifiuta (403). La DNAT lo tiene in locale.
PUBLIC_IP=""
if [ -n "$DOMAIN" ]; then
    PUBLIC_IP="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1; exit}' || true)"
fi
if [ -n "$PUBLIC_IP" ]; then
    python3 - "$WG_DIR/wg0.conf" "$PUBLIC_IP" "$WG_SERVER" <<'PY'
import sys

path, public_ip, server = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(path, encoding="utf-8").read()
if "# opencare-dnat" in text:
    sys.exit(0)
insert = (
    "# opencare-dnat: traffico VPN verso l'IP pubblico trattato in locale\n"
    f"PostUp = iptables -t nat -C PREROUTING -i %i -d {public_ip} -p tcp --dport 80 -j DNAT --to-destination {server} 2>/dev/null || iptables -t nat -I PREROUTING 1 -i %i -d {public_ip} -p tcp --dport 80 -j DNAT --to-destination {server}\n"
    f"PostUp = iptables -t nat -C PREROUTING -i %i -d {public_ip} -p tcp --dport 443 -j DNAT --to-destination {server} 2>/dev/null || iptables -t nat -I PREROUTING 1 -i %i -d {public_ip} -p tcp --dport 443 -j DNAT --to-destination {server}\n"
    f"PostDown = iptables -t nat -D PREROUTING -i %i -d {public_ip} -p tcp --dport 80 -j DNAT --to-destination {server} 2>/dev/null || true; iptables -t nat -D PREROUTING -i %i -d {public_ip} -p tcp --dport 443 -j DNAT --to-destination {server} 2>/dev/null || true\n"
)
lines = text.splitlines(keepends=True)
out, done = [], False
for line in lines:
    out.append(line)
    if not done and line.startswith("Address = "):
        out.append(insert)
        done = True
if not done:
    sys.exit(1)
open(path, "w", encoding="utf-8").write("".join(out))
PY
    for port in 80 443; do
        iptables -t nat -C PREROUTING -i wg0 -d "$PUBLIC_IP" -p tcp --dport "$port" \
            -j DNAT --to-destination "$WG_SERVER" 2>/dev/null \
            || iptables -t nat -I PREROUTING 1 -i wg0 -d "$PUBLIC_IP" -p tcp --dport "$port" \
                -j DNAT --to-destination "$WG_SERVER"
    done
    if command -v netfilter-persistent >/dev/null 2>&1; then
        netfilter-persistent save >/dev/null 2>&1 || true
    fi
    ok "accesso VPN a https://$DOMAIN instradato in locale (DNAT su $WG_SERVER)"
else
    [ -z "$DOMAIN" ] || warn "non risolvo $DOMAIN: DNAT per la VPN non aggiunta"
fi

systemctl enable --now wg-quick@wg0
systemctl is-active --quiet wg-quick@wg0 || die "WireGuard non parte: journalctl -u wg-quick@wg0"

if [ -n "$WG_DEVICE" ]; then
    bash "$APP_DIR/deploy/wg-add-client.sh" "$WG_DEVICE" "$DOMAIN" \
        || warn "dispositivo VPN non creato: esegui deploy/wg-add-client.sh"
fi

# Pubblica tutti i .conf dei dispositivi per il portale pubblico /vpn.
install -d -m 750 -o root -g "$APP_USER" "$APP_DIR/data/vpn-clients"
for conf in "$WG_DIR"/clients/*.conf; do
    [ -f "$conf" ] || continue
    install -m 640 -o root -g "$APP_USER" "$conf" \
        "$APP_DIR/data/vpn-clients/$(basename "$conf")"
done
ok "configurazioni VPN pubblicate per il portale /vpn"

# --- nginx ----------------------------------------------------------------
say "Sito nginx (risponde solo dalla VPN)"
ACME_WEBROOT=/var/www/opencare-acme
install -d -m 755 "$ACME_WEBROOT"
sed -e "s|/opt/opencare|$APP_DIR|g" -e "s|server_name _;|server_name ${DOMAIN:-_};|" \
    -e "s|/var/www/opencare-acme|$ACME_WEBROOT|g" \
    "$APP_DIR/deploy/nginx-opencare.conf" > /etc/nginx/sites-available/opencare
ln -sf /etc/nginx/sites-available/opencare /etc/nginx/sites-enabled/opencare
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

# --- certificato ----------------------------------------------------------
if [ -n "$DOMAIN" ]; then
    say "Certificato HTTPS (Let's Encrypt)"
    certbot certonly --webroot -w "$ACME_WEBROOT" -d "$DOMAIN" \
        --non-interactive --agree-tos -m "$EMAIL" --keep-until-expiring \
        --deploy-hook "systemctl reload nginx" \
        || die "certificato non ottenuto: controlla DNS e porta 80 nella Security List, poi rilancia"
    [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ] \
        || die "certificato assente in /etc/letsencrypt/live/$DOMAIN"
    sed -e "s|__DOMAIN__|$DOMAIN|g" -e "s|/opt/opencare|$APP_DIR|g" \
        "$APP_DIR/deploy/nginx-opencare-tls.conf" >> /etc/nginx/sites-available/opencare
    nginx -t && systemctl reload nginx
    ok "HTTPS attivo sulla VPN"
fi
ok "sito attivo: solo dalla VPN"

# --- verifica -------------------------------------------------------------
say "Verifica finale"
systemctl is-active --quiet opencare-api || die "opencare-api non è attivo: journalctl -u opencare-api -n 50"
curl -fsS -o /dev/null http://127.0.0.1:8000/api/v1/health \
    || die "l'API non risponde su 127.0.0.1:8000"
ok "API attiva e raggiungibile"

printf '\n\033[1;32mInstallazione completata.\033[0m\n\n'
printf '   Indirizzo:  %s\n' "$ORIGIN"
printf '   Struttura:  SETUP01\n'
printf '   Utente:     %s\n' "$ADMIN_USER"
if [ -n "$GENERATED_PASSWORD" ]; then
    printf '   Password:   %s   (cambiala al primo accesso)\n' "$GENERATED_PASSWORD"
else
    printf '   Password:   quella che hai scelto\n'
fi
if [ -n "$DOMAIN" ]; then
    printf '   Portale VPN: https://%s/vpn   (scarica QR e file .conf con utente e password)\n' "$DOMAIN"
fi
printf '   VPN:        WireGuard UDP 51820, dispositivo "%s"\n' "$WG_DEVICE"
printf '               file: /etc/wireguard/clients/%s.conf (QR mostrato sopra)\n' "$WG_DEVICE"
printf '               senza VPN il sito non risponde\n'
printf '\n   Per avviare o fermare il servizio usa ./deploy/run.sh\n'
printf '   Documentazione di esercizio: %s/production.md\n\n' "$APP_DIR"
