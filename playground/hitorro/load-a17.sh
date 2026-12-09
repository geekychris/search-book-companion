#!/usr/bin/env bash
# Load the A17 corpus into a running HiTorro playground.
#
#   ./load-a17.sh                          corpus/a17/records.ndjson (or the bundled sample if absent)
#   ./load-a17.sh path/to/records.ndjson   another file of A17-shaped records
#   ./load-a17.sh - < records.ndjson       records on stdin
#
# What it does, all through the app's REST API:
#   1. converts the records to JVS documents of type a17_record (lib/a17_to_jvs.py);
#   2. makes them the dataset of the Search tab and indexes it with NLP enrichment
#      (POST /api/jvs/search/index): Lucene index "documents" + RocksDB store, keys "a17/<source_id>";
#   3. creates the retrieval index "a17" (type a17_record) with its RocksDB document store and indexes
#      the same documents into it (POST /api/retrieval/indexes/a17/documents), for the Retrieval tab,
#      the postings viewer and the retrieval pipeline.
#
# Environment: A17_ENRICH_TAGS (default basic,segmented,ner; empty = no enrichment),
#              HITORRO_PORT / HITORRO_URL, HITORRO_RUNTIME (the server's working directory).
# If the playground is running in Docker (and not natively), the load runs inside the container.
set -euo pipefail
. "$(dirname "$0")/lib/common.sh"

TAGS="${A17_ENRICH_TAGS-basic,segmented,ner}"
BATCH="${A17_BATCH:-100}"
DEFAULT_RECORDS="$REPO_ROOT/corpus/a17/records.ndjson"
SAMPLE="$PG_HOME/fixtures/a17-sample.ndjson"
RECORDS="${1:-$DEFAULT_RECORDS}"

if [ "$RECORDS" != "-" ] && [ ! -f "$RECORDS" ]; then
  if [ "$RECORDS" = "$DEFAULT_RECORDS" ]; then
    warn "$DEFAULT_RECORDS not found; loading the 8-record sample in fixtures/ instead"
    RECORDS="$SAMPLE"
  else
    die "no such file: $RECORDS"
  fi
fi

# Running in Docker and not natively? Hand the records to the container's copy of this script.
if [ -z "${HITORRO_IN_CONTAINER:-}" ] && ! native_pid >/dev/null && command -v docker >/dev/null 2>&1 \
   && (cd "$PG_HOME" && docker compose ps --status running -q 2>/dev/null | grep -q .); then
  say "Playground is running in Docker; loading inside the container"
  if [ "$RECORDS" = "-" ]; then src=/dev/stdin; else src="$RECORDS"; fi
  cd "$PG_HOME" && exec docker compose exec -T -e A17_ENRICH_TAGS="$TAGS" hitorro \
    /opt/playground/load-a17.sh - < "$src"
fi

need curl; need python3
healthy || die "the playground isn't answering at $URL (start it with ./run.sh)"
[ -d "$RUNTIME/data" ] || die "server working directory $RUNTIME/data not found (set HITORRO_RUNTIME)"

JVS="$RUNTIME/data/a17-jvs.ndjson"
say "Converting ${RECORDS/#$REPO_ROOT\//} to JVS documents"
if [ "$RECORDS" = "-" ]; then
  python3 -I "$PG_HOME/lib/a17_to_jvs.py" - > "$JVS.tmp"
else
  python3 -I "$PG_HOME/lib/a17_to_jvs.py" "$RECORDS" > "$JVS.tmp"
fi
mv "$JVS.tmp" "$JVS"
COUNT="$(grep -c . "$JVS")"

# The Search and NDJSON Pipeline tabs read data/demo-documents.ndjson from the working directory.
cp "$JVS" "$RUNTIME/data/demo-documents.ndjson"

post() {  # post PATH JSON-FILE-OR-STRING -> response body; fails on an "error" field
  local path="$1" body="$2" out
  if [ -f "$body" ]; then out="$(curl -sS -m 3600 -X POST "$URL$path" -H 'Content-Type: application/json' --data-binary @"$body")"
  else out="$(curl -sS -m 3600 -X POST "$URL$path" -H 'Content-Type: application/json' -d "$body")"; fi
  if printf '%s' "$out" | python3 -I -c 'import json,sys; d=json.load(sys.stdin); sys.exit(1 if isinstance(d,dict) and (d.get("error") or d.get("success") is False) else 0)'; then
    printf '%s' "$out"
  else
    die "POST $path failed: $out"
  fi
}

start=$(date +%s)
say "Search tab: indexing $COUNT documents into \"documents\" (enrich: ${TAGS:-none})"
out="$(post /api/jvs/search/index "{\"enrichTags\":\"$TAGS\"}")"
printf '    %s\n' "$out"

say "Retrieval tab: index \"a17\" (type a17_record) with its RocksDB document store"
post /api/retrieval/kvstore/enable '{}' >/dev/null
post /api/retrieval/indexes '{"name":"a17","typeName":"a17_record"}' >/dev/null   # creates or clears
tmpdir="$(mktemp -d)"; trap 'rm -rf "$tmpdir"' EXIT
python3 -I - "$JVS" "$tmpdir" "$BATCH" "$TAGS" <<'EOF'
import json, sys
src, out, size, tags = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
docs = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
for n, i in enumerate(range(0, len(docs), size)):
    body = {"documents": docs[i:i + size]}
    if tags:
        body["enrichTags"] = tags
    json.dump(body, open(f"{out}/batch-{n:05d}.json", "w"), ensure_ascii=False)
EOF
done_docs=0
for f in "$tmpdir"/batch-*.json; do
  out="$(post /api/retrieval/indexes/a17/documents "$f")"
  done_docs=$((done_docs + $(printf '%s' "$out" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["indexed"])')))
  printf '    %s/%s\r' "$done_docs" "$COUNT"
done
echo

# Check that both indexes see every document.
hits="$(curl -sS -G "$URL/api/jvs/search" --data-urlencode 'q=*:*' --data-urlencode 'limit=1' \
        | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("totalHits"))')"
rhits="$(curl -sS -X POST "$URL/api/retrieval/execute" -H 'Content-Type: application/json' \
        -d '{"indexName":"a17","query":{"search":{"query":"*:*","limit":1}}}' \
        | python3 -I -c 'import json,sys; print(json.load(sys.stdin).get("totalHits"))')"
[ "$hits" = "$COUNT" ] && [ "$rhits" = "$COUNT" ] || die "expected $COUNT documents, Search index has $hits, retrieval index has $rhits"
say "Loaded $COUNT A17 documents in $(( $(date +%s) - start ))s (Search index: $hits, retrieval index \"a17\": $rhits)"
