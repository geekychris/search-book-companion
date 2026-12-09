# Shared settings and helpers for the HiTorro playground scripts. Source it; don't run it.
# shellcheck disable=SC2034  # variables here are used by the scripts that source this file
# shellcheck shell=bash

PG_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"       # playground/hitorro
REPO_ROOT="$(cd "$PG_HOME/../.." && pwd)"                        # search-book-companion

# shellcheck source=../versions.env
. "$PG_HOME/versions.env"

WORK="${HITORRO_WORK:-$PG_HOME/.work}"           # everything fetched, built or written at run time
SRC="$WORK/src"
APP_DIR="$SRC/hitorro-jvs-example-springboot"
ALL_DIR="$SRC/hitorro-all"
HT_BIN="${HT_BIN:-$WORK/ht_bin}"                 # config/ + data/ that HiTorro reads (HT_BIN)
RUNTIME="${HITORRO_RUNTIME:-$WORK/runtime}"      # the server's working directory (data/kvstore, ...)
LOGS="$WORK/logs"
PIDFILE="$WORK/playground.pid"
M2="${HITORRO_M2:-$WORK/m2}"                     # isolated Maven repository, so pins are honoured
JAR_NAME=hitorro-jsontypesystem-example-springboot-1.0.0.jar

PORT="${HITORRO_PORT:-8080}"
BIND="${HITORRO_BIND:-127.0.0.1}"
URL="${HITORRO_URL:-http://127.0.0.1:$PORT}"

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

need() { command -v "$1" >/dev/null 2>&1 || die "$1 is required${2:+ ($2)}"; }

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# The marker that says which pinned sources a build came from.
build_stamp() { echo "app=$HITORRO_APP_SHA maven=$HITORRO_MAVEN_SHA"; }

native_pid() {
  [ -f "$PIDFILE" ] || return 1
  local pid; pid="$(cat "$PIDFILE")"
  kill -0 "$pid" 2>/dev/null && echo "$pid"
}

healthy() { curl -sf -m 5 "$URL/api/jvs/status" >/dev/null 2>&1; }

# wait_healthy SECONDS [PID]: poll the status endpoint; fail early if PID dies.
wait_healthy() {
  local timeout="$1" pid="${2:-}" i=0
  while [ "$i" -lt "$timeout" ]; do
    healthy && return 0
    if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then return 1; fi
    sleep 1; i=$((i + 1))
  done
  return 1
}
