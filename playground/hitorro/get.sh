#!/usr/bin/env bash
# Fetch the pinned HiTorro playground sources, NLP data and config into .work/, and assemble HT_BIN.
#
#   ./get.sh            fetch what's missing or out of date (safe to re-run)
#   ./get.sh --force    fetch everything again
#
# Needs git and curl (and python3 to write the NER label file). Uses public GitHub and Hugging Face
# URLs only, no credentials. Writes nothing outside playground/hitorro/.work/ (or $HITORRO_WORK).
#
# Environment: HITORRO_NER_ONNX=0 skips the 280 MB multilingual NER model.
set -euo pipefail
. "$(dirname "$0")/lib/common.sh"

FORCE=0
[ "${1:-}" = "--force" ] && FORCE=1

need git; need curl
mkdir -p "$SRC" "$LOGS"

# fetch_pinned URL SHA DIR [SPARSE_PATH...]: a shallow checkout of exactly SHA (optionally sparse).
fetch_pinned() {
  local url="$1" sha="$2" dir="$3"; shift 3
  if [ "$FORCE" = 0 ] && [ -d "$dir/.git" ] && [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" = "$sha" ]; then
    echo "    $(basename "$dir") already at ${sha:0:12}"
    return
  fi
  rm -rf "$dir"; mkdir -p "$dir"
  git -C "$dir" init -q
  git -C "$dir" remote add origin "$url"
  if [ $# -gt 0 ]; then
    git -C "$dir" sparse-checkout set --no-cone "$@"
  fi
  git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$sha"
  git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
  echo "    $(basename "$dir") checked out at ${sha:0:12}"
}

say "Fetching the playground app (hitorro-jvs-example-springboot)"
fetch_pinned "$HITORRO_APP_REPO" "$HITORRO_APP_SHA" "$APP_DIR"

say "Fetching config and NLP data from hitorro-all (sparse, ~110 MB)"
# shellcheck disable=SC2086  # HITORRO_ALL_PATHS is a space-separated list on purpose
fetch_pinned "$HITORRO_ALL_REPO" "$HITORRO_ALL_SHA" "$ALL_DIR" $HITORRO_ALL_PATHS

say "Pinning hitorro-maven to ${HITORRO_MAVEN_SHA:0:12}"
sed "s/@HITORRO_MAVEN_SHA@/$HITORRO_MAVEN_SHA/" "$PG_HOME/maven/settings.xml" > "$WORK/settings.pinned.xml"

ONNX_DIR="$WORK/models/ner-multilingual"
if [ "${HITORRO_NER_ONNX:-1}" = 0 ]; then
  say "Skipping the multilingual NER model (HITORRO_NER_ONNX=0)"
elif [ "$FORCE" = 0 ] && [ -f "$ONNX_DIR/.ok" ] && [ "$(cat "$ONNX_DIR/.ok")" = "$NER_ONNX_HF_REV" ]; then
  say "Multilingual NER model already present"
else
  need python3 "to write id2labels.json"
  say "Downloading the multilingual NER model (ONNX, ~280 MB, pinned ${NER_ONNX_HF_REV:0:12})"
  rm -rf "$ONNX_DIR.tmp"; mkdir -p "$ONNX_DIR.tmp"
  base="https://huggingface.co/$NER_ONNX_HF_REPO/resolve/$NER_ONNX_HF_REV"
  curl -fL --retry 3 -sS "$base/config.json" -o "$ONNX_DIR.tmp/config.json"
  curl -fL --retry 3 -sS "$base/tokenizer.json" -o "$ONNX_DIR.tmp/tokenizer.json"
  curl -fL --retry 3 --progress-bar "$base/$NER_ONNX_MODEL_FILE" -o "$ONNX_DIR.tmp/model.onnx"
  [ "$(sha256 "$ONNX_DIR.tmp/model.onnx")" = "$NER_ONNX_MODEL_SHA256" ] || die "model.onnx checksum mismatch"
  [ "$(sha256 "$ONNX_DIR.tmp/tokenizer.json")" = "$NER_ONNX_TOKENIZER_SHA256" ] || die "tokenizer.json checksum mismatch"
  # HiTorro's OnnxNerFinder wants {"0": "O", "1": "B-DATE", ...} in id2labels.json.
  python3 -I -c 'import json,sys; c=json.load(open(sys.argv[1])); json.dump({str(k): v for k, v in c["id2label"].items()}, open(sys.argv[2], "w"), indent=1)' \
    "$ONNX_DIR.tmp/config.json" "$ONNX_DIR.tmp/id2labels.json"
  echo "$NER_ONNX_HF_REV" > "$ONNX_DIR.tmp/.ok"
  rm -rf "$ONNX_DIR"; mv "$ONNX_DIR.tmp" "$ONNX_DIR"
fi

say "Assembling HT_BIN at $HT_BIN"
# config: hitorro-all's config, then the app's own type/index config, then the A17 type on top.
rm -rf "$HT_BIN"; mkdir -p "$HT_BIN/data"
cp -R "$ALL_DIR/config" "$HT_BIN/config"
for sub in types schemas jsonconfigs; do
  [ -d "$APP_DIR/config/$sub" ] && mkdir -p "$HT_BIN/config/$sub" && cp "$APP_DIR/config/$sub"/*.json "$HT_BIN/config/$sub/"
done
if compgen -G "$PG_HOME/config/types/*.json" >/dev/null; then   # absent in the Docker fetch layer
  cp "$PG_HOME"/config/types/*.json "$HT_BIN/config/types/"
fi
# data: relative symlinks into the hitorro-all checkout (the Docker build copies them with cp -L).
rel_all="$(python3 -I -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$ALL_DIR/data" "$HT_BIN/data" 2>/dev/null || echo "$ALL_DIR/data")"
for entry in "$ALL_DIR"/data/*; do
  ln -s "$rel_all/$(basename "$entry")" "$HT_BIN/data/$(basename "$entry")"
done
if [ "${HITORRO_NER_ONNX:-1}" != 0 ] && [ -f "$ONNX_DIR/.ok" ]; then
  mkdir -p "$HT_BIN/data/opennlpmodels-onnx"
  rel_models="$(python3 -I -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$ONNX_DIR" "$HT_BIN/data/opennlpmodels-onnx" 2>/dev/null || echo "$ONNX_DIR")"
  ln -s "$rel_models" "$HT_BIN/data/opennlpmodels-onnx/ner-multilingual"
fi

say "Sources ready: $(build_stamp)"
