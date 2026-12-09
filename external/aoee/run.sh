#!/usr/bin/env bash
# Build AOEE's aoee-core at the pinned commit and run the ch10 encodings demo.
#
#   ./run.sh            demo only (about 10 s warm, 30-60 s on first build)
#   ./run.sh --tests    also run aoee-core's own unit tests (146 tests)
#
# Output is also written to external/.work/results/aoee.txt
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT="$(dirname "$HERE")"
WORK="$EXT/.work"
export CARGO_TARGET_DIR="$WORK/aoee-target"
RUN_TESTS=0
for a in "$@"; do
  case "$a" in
    --tests) RUN_TESTS=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

command -v cargo >/dev/null || { echo "cargo not found: install Rust from https://rustup.rs" >&2; exit 1; }
[ -d "$WORK/aoee-src/aoee/aoee-core" ] || "$HERE/get.sh"
mkdir -p "$WORK/results"
OUT="$WORK/results/aoee.txt"

{
  echo "# AOEE encodings demo — $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# AOEE commit $(git -C "$WORK/aoee-src" rev-parse --short HEAD); $(cargo --version); $(uname -sm)"
} | tee "$OUT"

if [ "$RUN_TESTS" = 1 ]; then
  echo "== aoee-core unit tests ==" | tee -a "$OUT"
  (cd "$WORK/aoee-src/aoee" && cargo test --release -q -p aoee-core 2>&1) | grep -E 'test result|FAILED|panicked' | tee -a "$OUT"
fi

echo "== building demo (external/aoee/demo) ==" >&2
(cd "$HERE/demo" && cargo build --release -q 2>/dev/null || cargo build --release)
"$CARGO_TARGET_DIR/release/aoee-encodings-demo" | tee -a "$OUT"
echo
echo "Saved to $OUT"
