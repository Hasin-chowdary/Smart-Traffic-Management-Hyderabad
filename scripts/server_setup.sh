#!/usr/bin/env bash
# One-time setup on a fresh Ubuntu server (tested target: Oracle Always Free,
# Ubuntu 22.04/24.04 on ARM). Installs Python, builds the venv, and registers
# the three services with systemd so they survive reboots.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
USER_NAME="$(whoami)"

echo "== system packages =="
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv python3-dev build-essential unzip

echo "== virtualenv =="
python3 -m venv .venv
./.venv/bin/pip install --quiet --upgrade pip

echo "== dependencies =="
./.venv/bin/pip install --quiet -r requirements.txt
# CPU-only torch: the GPU build is ~2 GB and there is no GPU here.
./.venv/bin/pip install --quiet torch --index-url https://download.pytorch.org/whl/cpu

if [ ! -f .env ]; then
  echo "ERROR: .env missing. Copy .env.example to .env and fill in TOMTOM_API_KEY." >&2
  exit 1
fi

echo "== systemd services =="
for svc in collector refresh portal; do
  case $svc in
    collector) EXEC="$ROOT/.venv/bin/python -u -m src.data.tile_collector" ;;
    refresh)   EXEC="$ROOT/.venv/bin/python -u -m src.refresh --loop" ;;
    portal)    EXEC="$ROOT/.venv/bin/python -u -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000" ;;
  esac
  sudo tee "/etc/systemd/system/hyd-$svc.service" >/dev/null <<EOF
[Unit]
Description=Hyderabad traffic — $svc
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER_NAME
WorkingDirectory=$ROOT
EnvironmentFile=$ROOT/.env
ExecStart=$EXEC
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
EOF
done

sudo systemctl daemon-reload
sudo systemctl enable --now hyd-collector hyd-refresh hyd-portal

echo
echo "services:"
systemctl is-active hyd-collector hyd-refresh hyd-portal | paste -d' ' \
  <(echo -e "collector\nrefresh\nportal") -
echo
echo "logs:    journalctl -u hyd-collector -f"
echo "portal:  http://\$(curl -s ifconfig.me):8000"
echo
echo "Port 8000 is not open by default on Oracle. Either add an ingress rule,"
echo "or run cloudflared on this box so nothing is exposed directly."
