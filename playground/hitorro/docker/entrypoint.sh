#!/usr/bin/env bash
# Container entrypoint: start the playground, wait until it answers, load A17, then stay in the
# foreground until the server exits. A17_LOAD=0 skips the load.
set -euo pipefail
. /opt/playground/lib/common.sh

mkdir -p "$RUNTIME/data"
ln -sfn "$HT_BIN/config" "$RUNTIME/config"
[ -f "$RUNTIME/data/demo-documents.ndjson" ] || cp /opt/app/upstream-demo-documents.ndjson "$RUNTIME/data/demo-documents.ndjson"
cp -n /opt/app/upstream-demo-documents.ndjson "$RUNTIME/data/upstream-demo-documents.ndjson" 2>/dev/null || true

cd "$RUNTIME"
# Inside the container the server listens on all interfaces; compose.yaml publishes the port on
# the host's 127.0.0.1 only.
# shellcheck disable=SC2086
java ${JAVA_OPTS:-} -DHT_BIN="$HT_BIN" -DHT_HOME="$HT_BIN" \
  -Dserver.address=0.0.0.0 -Dserver.port=8080 \
  -Dlogging.level.opennlp.tools.util.XmlUtil=ERROR \
  -jar /opt/app/app.jar &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null; wait "$pid"' TERM INT

if wait_healthy 180 "$pid"; then
  say "Playground is up"
  if [ "${A17_LOAD:-1}" != 0 ]; then
    /opt/playground/load-a17.sh || warn "loading A17 failed; the playground is still up (retry: ./load-a17.sh)"
  fi
  say "HiTorro playground ready: http://127.0.0.1:${HITORRO_HOST_PORT:-8080}/  (exercises: playground/hitorro/tour.md)"
else
  warn "the playground did not become healthy"
fi
wait "$pid"
