#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Avvia OpenCare (API + nginx) e mostra l'indirizzo da aprire.
#
#   ./deploy/run.sh            avvia (o riavvia se era già attivo)
#   ./deploy/run.sh stop       ferma il servizio
#   ./deploy/run.sh restart    riavvia
#   ./deploy/run.sh status     stato dei servizi e salute dell'API
#   ./deploy/run.sh logs       log dell'API in tempo reale (Ctrl+C per uscire)
#
# Chiede sudo da solo. Con doppio clic, impostando "Esegui" per i file di testo
# eseguibili, fa partire tutto e apre il browser.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$APP_DIR/.env"
ACTION="${1:-start}"

say() { printf '\033[1;36m%s\033[0m\n' "$*"; }
bad() { printf '\033[31m%s\033[0m\n' "$*"; }

# Doppio clic senza terminale: riapri in una finestra (serve per sudo).
if [ ! -t 0 ] && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    for term in x-terminal-emulator gnome-terminal konsole xfce4-terminal xterm; do
        command -v "$term" >/dev/null 2>&1 || continue
        case "$term" in
            gnome-terminal) exec "$term" -- bash -c 'bash "$@"' bash "$0" "$@" ;;
            *) exec "$term" -e bash -c 'bash "$@"' bash "$0" "$@" ;;
        esac
    done
fi

if [ "$(id -u)" -ne 0 ]; then
    exec sudo bash "$0" "$@"
fi

# Se lo script è copiato fuori dal progetto, usa l'installazione standard.
if [ ! -f "$ENV_FILE" ] && [ -f /opt/opencare/.env ]; then
    APP_DIR=/opt/opencare
    ENV_FILE="$APP_DIR/.env"
fi

[ -f "$ENV_FILE" ] || {
    bad "OpenCare non è ancora installato: esegui prima ./deploy/install.sh"
    exit 1
}

site_url() {
    local origin
    origin="$(sed -n 's/^OPENCARE_ALLOWED_ORIGINS=\[\"\([^\"]*\)\"\].*/\1/p' "$ENV_FILE" | head -1)"
    printf '%s' "${origin:-http://127.0.0.1}"
}

wait_health() {
    local attempt
    for attempt in $(seq 1 30); do
        if curl -fsS -o /dev/null --max-time 2 http://127.0.0.1:8000/api/v1/health; then
            return 0
        fi
        sleep 1
    done
    return 1
}

case "$ACTION" in
    start|restart)
        say "Avvio di OpenCare…"
        systemctl enable opencare-api nginx >/dev/null 2>&1 || true
        if [ "$ACTION" = "restart" ]; then
            systemctl restart opencare-api
            systemctl reload nginx
        else
            systemctl start opencare-api
            systemctl start nginx
        fi
        if wait_health; then
            say "OpenCare è attivo: $(site_url)"
            if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v xdg-open >/dev/null 2>&1; then
                xdg-open "$(site_url)" >/dev/null 2>&1 || true
            fi
        else
            bad "L'API non risponde: controlla i log con ./deploy/run.sh logs"
            exit 1
        fi
        ;;
    stop)
        say "Arresto di OpenCare…"
        systemctl stop opencare-api
        systemctl stop nginx
        say "Servizi fermati."
        ;;
    status)
        systemctl --no-pager status opencare-api nginx || true
        if curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:8000/api/v1/health; then
            say "API: raggiungibile — sito: $(site_url)"
        else
            bad "API: non raggiungibile"
        fi
        ;;
    logs)
        journalctl -u opencare-api -n 50 -f
        ;;
    *)
        bad "Comando sconosciuto: $ACTION"
        printf 'Uso: %s [start|stop|restart|status|logs]\n' "$0"
        exit 2
        ;;
esac
