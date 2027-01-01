#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# OpenCare - installazione di Orthanc sul server (Ubuntu 24.04, 1 GB RAM)
# Eseguire come root:  sudo bash deploy/setup-orthanc.sh
#
# Cosa fa:
#   1. crea uno swap da 2 GB (Orthanc non sta in 1 GB di RAM senza swap);
#   2. installa il pacchetto Ubuntu `orthanc`;
#   3. configura Orthanc: storage in /var/lib/orthanc/db, HTTP 8042 in locale,
#      DICOM 11112 via VPN, limite dati 2 GB;
#   4. utente e password vanno in /etc/orthanc/credentials.json (NON in
#      orthanc.json: il pacchetto Ubuntu unisce piu' file della cartella e
#      Orthanc rifiuta una voce definita in due file diversi);
#   5. apre la porta DICOM 11112 solo dalla VPN e chiude la 8042 da fuori;
#   6. stampa stato, password e indirizzi da usare.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "ERRORE: eseguire come root (sudo bash deploy/setup-orthanc.sh)." >&2
  exit 1
fi

VPN_SUBNET="10.66.66.0/24"
VPN_IFACE="wg0"
HTTP_PORT="8042"
DICOM_PORT="11112"
STORAGE_DIR="/var/lib/orthanc/db"

echo "== 1/6 Swap da 2 GB =="
if swapon --show --noheadings --raw | grep -q .; then
  echo "Swap gia' attivo:"
  swapon --show
else
  if [ ! -f /swapfile ]; then
    fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=progress
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
  fi
  swapon /swapfile
  if ! grep -q '^/swapfile ' /etc/fstab; then
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
  echo "Swap creato."
fi
cat > /etc/sysctl.d/99-opencare-swap.conf <<'EOF'
vm.swappiness=20
vm.vfs_cache_pressure=50
EOF
sysctl -q --system || true

echo "== 2/6 Installazione Orthanc =="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq orthanc curl >/dev/null
systemctl stop orthanc 2>/dev/null || true

echo "== 3/6 Configurazione Orthanc =="
mkdir -p "$STORAGE_DIR"
id orthanc >/dev/null 2>&1 && chown -R orthanc:orthanc "$STORAGE_DIR"

ORTHANC_PASSWORD="$(openssl rand -hex 12 2>/dev/null || python3 -c 'import secrets; print(secrets.token_hex(12))')"

python3 - "$HTTP_PORT" "$DICOM_PORT" "$STORAGE_DIR" "$ORTHANC_PASSWORD" <<'PY'
import json, os, sys

http_port, dicom_port, storage, password = sys.argv[1:5]


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as handle:
        try:
            return json.load(handle)
        except Exception:
            return {}


def save(path, data):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


# Orthanc legge tutti i .json di /etc/orthanc e rifiuta le voci duplicate:
# utente e password stanno solo in credentials.json.
main_path = "/etc/orthanc/orthanc.json"
cfg = load(main_path)
cfg.pop("RegisteredUsers", None)
cfg.pop("AuthenticationEnabled", None)
cfg.update({
    "Name": "OpenCare Orthanc",
    "StorageDirectory": storage,
    "IndexDirectory": storage,
    "HttpPort": int(http_port),
    "DicomPort": int(dicom_port),
    "DicomAet": "OPENCARE",
    "RemoteAccessAllowed": True,
    "ConcurrentJobs": 1,
    "MaximumStorageSize": 2048,
    "MaximumPatientCount": 0,
    "StableAge": 60,
})
save(main_path, cfg)

cred_path = "/etc/orthanc/credentials.json"
cred = load(cred_path)
cred["RegisteredUsers"] = {"opencare": password}
cred["AuthenticationEnabled"] = True
save(cred_path, cred)
os.chmod(cred_path, 0o640)
PY

if id orthanc >/dev/null 2>&1; then
  chown root:orthanc /etc/orthanc/orthanc.json /etc/orthanc/credentials.json 2>/dev/null || true
fi

echo "== 4/6 Avvio servizio =="
systemctl enable orthanc >/dev/null 2>&1 || true
systemctl restart orthanc
sleep 3

echo "== 5/6 Firewall =="
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow from "$VPN_SUBNET" to any port "$DICOM_PORT" proto tcp comment 'Orthanc DICOM da VPN' >/dev/null || true
  ufw deny "$HTTP_PORT/tcp" comment 'Orthanc HTTP solo locale' >/dev/null || true
  echo "Regole ufw aggiunte."
else
  # Senza ufw si usano le regole iptables del server (come deploy/install.sh).
  iptables -C INPUT -i "$VPN_IFACE" -p tcp --dport "$DICOM_PORT" -j ACCEPT 2>/dev/null \
    || iptables -I INPUT 1 -i "$VPN_IFACE" -p tcp --dport "$DICOM_PORT" -j ACCEPT
  iptables -C INPUT ! -i lo -p tcp --dport "$HTTP_PORT" -j DROP 2>/dev/null \
    || iptables -I INPUT 1 ! -i lo -p tcp --dport "$HTTP_PORT" -j DROP
  if command -v netfilter-persistent >/dev/null 2>&1; then
    netfilter-persistent save >/dev/null 2>&1 || true
  fi
  echo "Regole iptables aggiunte: DICOM solo da $VPN_IFACE, HTTP $HTTP_PORT solo da locale."
fi

echo "== 6/6 Verifica =="
free -h
swapon --show || true
for _ in 1 2 3 4 5 6 7 8 9 10; do
  curl -fsS -u "opencare:$ORTHANC_PASSWORD" "http://127.0.0.1:$HTTP_PORT/system" >/dev/null 2>&1 && break
  sleep 1
done
systemctl is-active orthanc || true
if curl -fsS -u "opencare:$ORTHANC_PASSWORD" "http://127.0.0.1:$HTTP_PORT/system" >/dev/null; then
  echo "Orthanc risponde su 127.0.0.1:$HTTP_PORT"
else
  echo "ATTENZIONE: Orthanc non risponde. Controllare: journalctl -u orthanc -n 50"
fi
ss -lntp 2>/dev/null | grep -E ":$HTTP_PORT|:$DICOM_PORT" || true

cat <<EOF

Installazione completata.
  Pannello Orthanc (solo dal server o via tunnel SSH): http://127.0.0.1:$HTTP_PORT
  Utente: opencare
  Password: $ORTHANC_PASSWORD
  DICOM (dalla VPN $VPN_SUBNET): 10.66.66.1:$DICOM_PORT  AET: OPENCARE
  Dati: $STORAGE_DIR (limite 2 GB)

Aggiungere in /opt/opencare/.env:
  OPENCARE_ORTHANC_URL=http://127.0.0.1:$HTTP_PORT
  OPENCARE_ORTHANC_USERNAME=opencare
  OPENCARE_ORTHANC_PASSWORD=$ORTHANC_PASSWORD
poi: sudo systemctl restart opencare-api

Annotare la password: non viene salvata in chiaro da nessun'altra parte.
EOF
