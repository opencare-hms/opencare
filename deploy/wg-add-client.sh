#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Aggiunge un dispositivo alla VPN WireGuard di OpenCare e stampa il file di
# configurazione e il QR (per l'app WireGuard su Android/iOS).
#
#   sudo ./deploy/wg-add-client.sh NOME [ENDPOINT]
#
# NOME: lettere, numeri, punto, trattino, underscore (es. tablet-reparto).
# ENDPOINT: dominio o IP pubblico del server; se manca lo ricava dal .env
# (origine https) oppure da api.ipify.org.
set -euo pipefail

WG_DIR="/etc/wireguard"
WG_PORT="51820"
WG_PREFIX="10.66.66."

if [ "$(id -u)" -ne 0 ]; then
    exec sudo bash "$0" "$@"
fi

NAME="${1:-}"
if [ -z "$NAME" ]; then
    echo "Uso: $0 NOME [ENDPOINT]" >&2
    exit 2
fi
case "$NAME" in
    *[!a-zA-Z0-9._-]*)
        echo "Nome non valido: usa lettere, numeri, punto, trattino, underscore." >&2
        exit 2
        ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$APP_DIR/.env"

if [ ! -f "$WG_DIR/server.pub" ] || [ ! -f "$WG_DIR/wg0.conf" ]; then
    echo "WireGuard non è configurato: esegui prima ./deploy/install.sh" >&2
    exit 1
fi

ENDPOINT="${2:-}"
if [ -z "$ENDPOINT" ] && [ -f "$ENV_FILE" ]; then
    ENDPOINT="$(sed -n 's/^OPENCARE_ALLOWED_ORIGINS=\["https\?:\/\/\([^"]*\)"\].*/\1/p' "$ENV_FILE" | head -1)"
fi
if [ -z "$ENDPOINT" ]; then
    ENDPOINT="$(curl -fsS --max-time 5 https://api.ipify.org || true)"
fi
if [ -z "$ENDPOINT" ]; then
    echo "Endpoint non determinato: passa dominio o IP come secondo argomento." >&2
    exit 1
fi

# Tunnel diviso: nella VPN passa solo il traffico verso OpenCare (rete VPN e
# IP pubblico del server); il resto di Internet resta diretto e funziona come
# sempre. Chi vuole tutto nella VPN può mettere AllowedIPs = 0.0.0.0/0.
if [[ "$ENDPOINT" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    ENDPOINT_IP="$ENDPOINT"
else
    ENDPOINT_IP="$(getent ahostsv4 "$ENDPOINT" 2>/dev/null | awk '{print $1; exit}' || true)"
fi
ALLOWED_IPS="10.66.66.0/24"
if [ -n "$ENDPOINT_IP" ]; then
    ALLOWED_IPS="$ALLOWED_IPS, ${ENDPOINT_IP}/32"
else
    echo "Attenzione: non risolvo $ENDPOINT in un IPv4; nella VPN andrà solo 10.66.66.0/24." >&2
fi

install -d -m 700 "$WG_DIR/clients"
CONF="$WG_DIR/clients/$NAME.conf"

show_qr() {
    if [ -t 1 ] && command -v qrencode >/dev/null 2>&1; then
        qrencode -t ansiutf8 < "$CONF"
    fi
}

# Copia il .conf in una cartella leggibile dal servizio opencare: la usa il
# portale /vpn per mostrare QR e file all'utente con lo stesso nome.
publish_conf() {
    if id -u opencare >/dev/null 2>&1; then
        local dir="$APP_DIR/data/vpn-clients"
        install -d -m 750 -o root -g opencare "$dir"
        install -m 640 -o root -g opencare "$CONF" "$dir/$NAME.conf"
    fi
}

if [ -f "$CONF" ]; then
    echo "Il dispositivo \"$NAME\" esiste già."
    echo "File: $CONF"
    publish_conf
    show_qr
    exit 0
fi

# Primo indirizzo libero dopo il server (.1).
LAST=1
for file in "$WG_DIR"/clients/*.conf; do
    [ -f "$file" ] || continue
    ip="$(sed -n 's/^Address = 10\.66\.66\.\([0-9][0-9]*\)\/32.*/\1/p' "$file" | head -1)"
    if [ -n "$ip" ] && [ "$ip" -gt "$LAST" ]; then
        LAST="$ip"
    fi
done
NEXT=$((LAST + 1))
if [ "$NEXT" -gt 254 ]; then
    echo "Indirizzi VPN esauriti." >&2
    exit 1
fi
CLIENT_IP="${WG_PREFIX}${NEXT}"

umask 077
CLIENT_KEY="$(wg genkey)"
CLIENT_PUB="$(printf '%s' "$CLIENT_KEY" | wg pubkey)"

{
    echo "[Interface]"
    echo "PrivateKey = $CLIENT_KEY"
    echo "Address = ${CLIENT_IP}/32"
    echo
    echo "[Peer]"
    echo "PublicKey = $(cat "$WG_DIR/server.pub")"
    echo "Endpoint = ${ENDPOINT}:${WG_PORT}"
    echo "AllowedIPs = $ALLOWED_IPS"
    echo "PersistentKeepalive = 25"
} > "$CONF"
chmod 600 "$CONF"

cat >> "$WG_DIR/wg0.conf" <<EOF

[Peer]
# $NAME
PublicKey = $CLIENT_PUB
AllowedIPs = ${CLIENT_IP}/32
EOF

if systemctl is-active --quiet wg-quick@wg0; then
    wg syncconf wg0 <(wg-quick strip wg0)
fi

publish_conf

echo "Dispositivo \"$NAME\" aggiunto alla VPN ($CLIENT_IP)."
echo "Il file è disponibile anche nel portale /vpn per l'utente \"$NAME\"."
echo "File: $CONF"
echo "Su Windows: copia il file e importalo nell'app WireGuard."
echo "Su tablet: nell'app WireGuard scegli \"Crea da codice QR\" e inquadra questo:"
show_qr
