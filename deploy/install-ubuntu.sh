#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Installa OpenCare su Ubuntu 24.04 (Oracle Cloud o qualsiasi altra VM).
#
# Uso, dalla radice del repository:
#   sudo ./deploy/install-ubuntu.sh                       # solo HTTP
#   sudo ./deploy/install-ubuntu.sh opencare.example.org admin@example.org
#
# Con dominio ed email lo script ottiene anche il certificato Let's Encrypt e
# reindirizza HTTP su HTTPS. Il TLS è necessario in produzione: il cookie di
# refresh è sempre Secure, quindi senza HTTPS la sessione non sopravvive al
# ricaricamento della pagina.
set -euo pipefail

APP_DIR=/opt/opencare
APP_USER=opencare
DOMAIN="${1:-}"
EMAIL="${2:-}"

say() { printf '\n== %s\n' "$*"; }
die() { printf 'ERRORE: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "eseguire con sudo"
[ -f "$APP_DIR/backend/pyproject.toml" ] || die "clonare prima il repository in $APP_DIR"
command -v python3.12 >/dev/null 2>&1 || die "python3.12 mancante: serve Ubuntu 24.04 LTS"
if [ -n "$DOMAIN" ] && [ -z "$EMAIL" ]; then die "con il dominio indicare anche l'email per Let's Encrypt"; fi

say "Pacchetti di sistema"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3.12-venv nginx curl ca-certificates nodejs npm git >/dev/null
if [ -n "$DOMAIN" ]; then
    apt-get install -y -qq certbot python3-certbot-nginx >/dev/null
fi

say "Utente di servizio $APP_USER"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
    useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi
mkdir -p "$APP_DIR/data"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 750 "$APP_DIR/data"

say "Ambiente Python"
sudo -u "$APP_USER" python3.12 -m venv "$APP_DIR/backend/.venv"
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m pip install -q -U pip
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m pip install -q -e "$APP_DIR/backend"

say "Configurazione (.env)"
if [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/deploy/env.production.example" "$APP_DIR/.env"
    key="$(sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/python" -m opencare.cli gen-key)"
    python3 - "$APP_DIR/.env" "$key" <<'PY'
import sys

path, key = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
text = text.replace("OPENCARE_MASTER_KEY=", f"OPENCARE_MASTER_KEY={key}", 1)
open(path, "w", encoding="utf-8").write(text)
PY
    chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
    chmod 600 "$APP_DIR/.env"
    echo "Creato $APP_DIR/.env con una nuova chiave maestra."
else
    echo "$APP_DIR/.env esiste già: non viene modificato."
fi

if [ -n "$DOMAIN" ]; then
    ORIGIN="https://$DOMAIN"
else
    ORIGIN="http://$(hostname -I | awk '{print $1}')"
fi
python3 - "$APP_DIR/.env" "$ORIGIN" <<'PY'
import json
import re
import sys

path, origin = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
line = "OPENCARE_ALLOWED_ORIGINS=" + json.dumps([origin])
text = re.sub(r"^OPENCARE_ALLOWED_ORIGINS=.*$", line, text, flags=re.M)
open(path, "w", encoding="utf-8").write(text)
print(f"Origine ammessa per le mutazioni: {origin}")
PY

say "Schema e dati iniziali"
sudo -u "$APP_USER" bash -c "cd '$APP_DIR' && backend/.venv/bin/python -m opencare.cli init-db"
sudo -u "$APP_USER" bash -c "cd '$APP_DIR' && backend/.venv/bin/python -m opencare.cli seed --admin-username admin"

say "Build dell'interfaccia web"
sudo -u "$APP_USER" bash -c "cd '$APP_DIR/frontend' && npm ci --silent && npm run build"

say "Servizio systemd"
install -m 644 "$APP_DIR/deploy/opencare-api.service" /etc/systemd/system/opencare-api.service
systemctl daemon-reload
systemctl enable --now opencare-api

say "Sito nginx"
install -m 644 "$APP_DIR/deploy/nginx-opencare.conf" /etc/nginx/sites-available/opencare
if [ -n "$DOMAIN" ]; then
    sed -i "s/server_name _;/server_name $DOMAIN;/" /etc/nginx/sites-available/opencare
fi
ln -sf /etc/nginx/sites-available/opencare /etc/nginx/sites-enabled/opencare
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

say "Firewall della VM"
# Le immagini Oracle hanno una regola REJECT finale: le porte vanno inserite
# prima, nella posizione usata dalla documentazione Oracle (INPUT 6).
for port in 80 443; do
    if ! iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null; then
        iptables -I INPUT 6 -p tcp --dport "$port" -j ACCEPT
    fi
done
if command -v netfilter-persistent >/dev/null 2>&1; then
    netfilter-persistent save >/dev/null 2>&1 || true
fi

if [ -n "$DOMAIN" ]; then
    say "Certificato TLS (Let's Encrypt)"
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "$EMAIL" --redirect
fi

say "Verifica"
systemctl is-active --quiet opencare-api || die "opencare-api non è attivo: journalctl -u opencare-api -n 50"
curl -fsS -o /dev/null http://127.0.0.1:8000/api/v1/health || die "l'API non risponde su 127.0.0.1:8000"
echo "API: attiva e raggiungibile."

if [ -n "$DOMAIN" ]; then
    echo "Interfaccia: https://$DOMAIN"
else
    echo "Interfaccia: http://$ORIGIN"
    echo
    echo "ATTENZIONE: senza HTTPS il cookie di refresh (Secure in produzione) viene"
    echo "scartato dal browser e la sessione non sopravvive al ricaricamento."
    echo "Quando il dominio punta alla VM, ripetere: sudo ./deploy/install-ubuntu.sh dominio email"
fi
echo
echo "Codice struttura per il primo accesso: SETUP01 - utente: admin, password"
echo "stampata qui sopra dal comando seed). Cambiare la password al primo login."
