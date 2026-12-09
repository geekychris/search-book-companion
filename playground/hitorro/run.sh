#!/usr/bin/env bash
# Start the HiTorro playground natively (Java 21 + Maven), loaded with the A17 corpus.
#
#   ./run.sh              fetch and build if needed, start on 127.0.0.1:8080, load A17, print the URL
#   ./run.sh --no-load    start without loading A17
#   ./run.sh --rebuild    rebuild the app even if the pinned build is present
#
# Environment: HITORRO_PORT (8080), HITORRO_NER_ONNX=0 (skip the multilingual NER model),
#              A17_ENRICH_TAGS, HITORRO_M2 (Maven repository; default .work/m2), JAVA_OPTS.
# Docker instead: `docker compose up --build` in this directory (see README.md).
set -euo pipefail
. "$(dirname "$0")/lib/common.sh"

LOAD=1 REBUILD=0
for a in "$@"; do
  case "$a" in
    --no-load) LOAD=0 ;;
    --rebuild) REBUILD=1 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) die "unknown option $a" ;;
  esac
done
T0=$(date +%s)

need java "Java 21 or later; or use Docker: docker compose up --build"
jv="$(java -XshowSettings:properties -version 2>&1 | awk -F'= ' '/java.specification.version/{print $2}')"
[ "${jv%%.*}" -ge 21 ] 2>/dev/null || die "Java 21 or later is required (found ${jv:-unknown})"

if pid="$(native_pid)"; then
  healthy && { say "Already running (pid $pid) at $URL/"; exit 0; }
  die "a playground process (pid $pid) is running but not answering at $URL; run ./stop.sh"
fi
if curl -s -m 2 -o /dev/null "http://127.0.0.1:$PORT/" 2>/dev/null; then
  die "port $PORT is in use. Stop whatever is using it (Docker playground: docker compose down), or set HITORRO_PORT"
fi

"$PG_HOME/get.sh"

JAR="$APP_DIR/target/$JAR_NAME"
STAMP="$WORK/build.stamp"
if [ "$REBUILD" = 1 ] || [ ! -f "$JAR" ] || [ "$(cat "$STAMP" 2>/dev/null)" != "$(build_stamp)" ]; then
  need mvn "Maven 3.9; or use Docker: docker compose up --build"
  say "Building the app against hitorro-maven@${HITORRO_MAVEN_SHA:0:12} (first build downloads ~340 MB into ${M2/#$PG_HOME\//})"
  (cd "$APP_DIR" && mvn -B -q -s "$WORK/settings.pinned.xml" -Dmaven.repo.local="$M2" -DskipTests package) \
    > "$LOGS/build.log" 2>&1 || { tail -40 "$LOGS/build.log"; die "build failed; full log in $LOGS/build.log"; }
  build_stamp > "$STAMP"
else
  say "Using the existing build ($(build_stamp))"
fi

# The server's working directory: data/ (RocksDB stores, the Search tab dataset) and config -> HT_BIN.
mkdir -p "$RUNTIME/data" "$LOGS"
ln -sfn "$HT_BIN/config" "$RUNTIME/config"
[ -f "$RUNTIME/data/upstream-demo-documents.ndjson" ] || cp "$APP_DIR/data/demo-documents.ndjson" "$RUNTIME/data/upstream-demo-documents.ndjson"
[ -f "$RUNTIME/data/demo-documents.ndjson" ] || cp "$APP_DIR/data/demo-documents.ndjson" "$RUNTIME/data/demo-documents.ndjson"

say "Starting the playground on $BIND:$PORT (log: ${LOGS/#$PG_HOME\//}/app.log)"
cd "$RUNTIME"
# shellcheck disable=SC2086  # JAVA_OPTS is a list of options
nohup java ${JAVA_OPTS:-} \
  -DHT_BIN="$HT_BIN" -DHT_HOME="$HT_BIN" \
  -Dserver.address="$BIND" -Dserver.port="$PORT" \
  -Dlogging.level.opennlp.tools.util.XmlUtil=ERROR \
  -jar "$JAR" > "$LOGS/app.log" 2>&1 < /dev/null &
echo $! > "$PIDFILE"
if ! wait_healthy 180 "$(cat "$PIDFILE")"; then
  tail -30 "$LOGS/app.log" >&2
  die "the playground did not become healthy; see $LOGS/app.log"
fi
status="$(curl -s "$URL/api/jvs/status")"
say "Up after $(( $(date +%s) - T0 ))s: $status"
printf '%s' "$status" | grep -q '"typeSystem":true' || warn "type system not initialised; check HT_BIN=$HT_BIN"

if [ "$LOAD" = 1 ]; then
  "$PG_HOME/load-a17.sh"
fi

cat <<EOF

  HiTorro playground: $URL/
  Ready in $(( $(date +%s) - T0 ))s. Exercises: playground/hitorro/tour.md. Stop with ./stop.sh

EOF
