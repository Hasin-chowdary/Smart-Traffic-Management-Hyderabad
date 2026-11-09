#!/usr/bin/env bash
# Start the three processes the live portal needs, and keep them running.
#
#   collector  polls TomTom on the tiered schedule
#   refresh    keeps forecasts current (the map updates without it; forecasts do not)
#   portal     serves the dashboard and API
#
# Logs land in logs/. Stop everything with scripts/stop_all.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
PORT="${PORT:-8000}"
mkdir -p logs

if [ ! -f .env ]; then
  echo "ERROR: .env missing — the collector needs TOMTOM_API_KEY." >&2
  exit 1
fi

start() {                       # start <name> <args...>
  local name=$1; shift
  if [ -f "logs/$name.pid" ] && kill -0 "$(cat "logs/$name.pid")" 2>/dev/null; then
    echo "  $name already running (pid $(cat "logs/$name.pid"))"
    return
  fi
  nohup "$PY" -u "$@" >> "logs/$name.log" 2>&1 &
  echo $! > "logs/$name.pid"
  echo "  $name started (pid $!) -> logs/$name.log"
}

echo "starting services:"
start collector -m src.data.tile_collector
start refresh   -m src.refresh --loop
start portal    -m uvicorn src.api.main:app --host 0.0.0.0 --port "$PORT"

sleep 3
echo
echo "portal:  http://localhost:$PORT"
echo "logs:    tail -f logs/*.log"
echo "stop:    scripts/stop_all.sh"
