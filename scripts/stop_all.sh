#!/usr/bin/env bash
# Stop everything started by start_all.sh.
set -uo pipefail
cd "$(dirname "$0")/.."

for name in collector refresh portal; do
  pidfile="logs/$name.pid"
  if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
    kill "$(cat "$pidfile")" && echo "  $name stopped"
  else
    echo "  $name not running"
  fi
  rm -f "$pidfile"
done
