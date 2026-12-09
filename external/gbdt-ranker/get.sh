#!/usr/bin/env bash
# Fetch gbdt_accelerated_ranker_framework at the pinned commit into
# external/.work/gbdt-src and create the Python venv external/.work/venv-gbdt.
# Needs: git, and uv (preferred) or python3 >= 3.10 with venv.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT="$(dirname "$HERE")"
# shellcheck source=../versions.env
source "$EXT/versions.env"
WORK="$EXT/.work"
SRC="$WORK/gbdt-src"
VENV="$WORK/venv-gbdt"
mkdir -p "$WORK"

if [ ! -d "$SRC/.git" ]; then
  echo "Cloning $GBDT_REPO ..."
  git clone -q "$GBDT_REPO" "$SRC"
fi
if ! git -C "$SRC" cat-file -e "$GBDT_SHA^{commit}" 2>/dev/null; then git -C "$SRC" fetch -q origin; fi
git -C "$SRC" -c advice.detachedHead=false checkout -q "$GBDT_SHA"
echo "gbdt_accelerated_ranker_framework at $(git -C "$SRC" rev-parse --short HEAD) in $SRC"

if [ ! -x "$VENV/bin/python" ]; then
  if command -v uv >/dev/null; then
    uv venv -q -p 3.12 "$VENV"
  else
    python3 -m venv "$VENV"
  fi
fi
# shellcheck disable=SC2086
if command -v uv >/dev/null; then
  VIRTUAL_ENV="$VENV" uv pip install -q $GBDT_PY_DEPS
else
  "$VENV/bin/pip" install -q $GBDT_PY_DEPS
fi
echo "venv: $VENV ($("$VENV/bin/python" -c 'import xgboost,numpy;print("xgboost",xgboost.__version__,"numpy",numpy.__version__)'))"
