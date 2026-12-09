#!/usr/bin/env bash
# Fetch AOEE at the pinned commit into external/.work/aoee-src.
# The upstream repository has ~690 MB of committed build output in aoee/target/,
# so this uses a blobless, sparse clone that skips it (~5 MB on disk).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT="$(dirname "$HERE")"
# shellcheck source=../versions.env
source "$EXT/versions.env"
WORK="$EXT/.work"
SRC="$WORK/aoee-src"
mkdir -p "$WORK"

if [ ! -d "$SRC/.git" ]; then
  echo "Cloning $AOEE_REPO (blobless, sparse, without aoee/target/) ..."
  git clone -q --filter=blob:none --no-checkout "$AOEE_REPO" "$SRC"
  git -C "$SRC" sparse-checkout set --no-cone '/*' '!/aoee/target/'
fi
if ! git -C "$SRC" cat-file -e "$AOEE_SHA^{commit}" 2>/dev/null; then
  git -C "$SRC" fetch -q origin
fi
git -C "$SRC" -c advice.detachedHead=false checkout -q "$AOEE_SHA"
echo "AOEE at $(git -C "$SRC" rev-parse --short HEAD) in $SRC ($(du -sh "$SRC" | cut -f1))"
