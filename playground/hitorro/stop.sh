#!/usr/bin/env bash
# Stop the HiTorro playground: the native process started by run.sh and/or the Docker Compose service.
#
#   ./stop.sh           stop it (the indexes are in memory, so they are gone; RocksDB stores stay)
#   ./stop.sh --clean   also delete the runtime state (.work/runtime, logs; keeps sources and build)
set -euo pipefail
. "$(dirname "$0")/lib/common.sh"

stopped=0
if pid="$(native_pid)"; then
  say "Stopping the native playground (pid $pid)"
  kill "$pid"
  for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  kill -0 "$pid" 2>/dev/null && { warn "still running; sending SIGKILL"; kill -9 "$pid" || true; }
  stopped=1
fi
rm -f "$PIDFILE"

if command -v docker >/dev/null 2>&1 && (cd "$PG_HOME" && docker compose ps -q 2>/dev/null | grep -q .); then
  say "Stopping the Docker playground"
  (cd "$PG_HOME" && docker compose down)
  stopped=1
fi

[ "$stopped" = 1 ] || say "Nothing was running"

if [ "${1:-}" = "--clean" ]; then
  say "Removing runtime state ($RUNTIME, $LOGS)"
  rm -rf "$RUNTIME" "$LOGS"
fi
