#!/usr/bin/env bash
# One-line install for the companion code of "Search, Discovery, and Answers":
#   curl -fsSL https://raw.githubusercontent.com/geekychris/search-book-companion/main/scripts/install.sh | bash
# Clones the repo (or updates an existing clone) and sets up the Python examples.
# Set SBC_DIR to choose where it goes (default: ./search-book-companion).
set -euo pipefail

REPO="${SBC_REPO:-https://github.com/geekychris/search-book-companion.git}"
DIR="${SBC_DIR:-$PWD/search-book-companion}"

need() { command -v "$1" >/dev/null 2>&1 || { echo "error: $1 is required. $2" >&2; exit 1; }; }
need git "Install git first."
need python3 "Install Python 3.11 or newer."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "error: Python 3.11 or newer is required." >&2; exit 1; }

if [ -d "$DIR/.git" ]; then
  echo "Updating $DIR"
  git -C "$DIR" pull --ff-only
else
  echo "Cloning into $DIR"
  git clone --depth 1 "$REPO" "$DIR"
fi
cd "$DIR"

if command -v uv >/dev/null 2>&1; then
  make setup
else
  echo "uv not found; using python3 -m venv"
  python3 -m venv .venv
  .venv/bin/pip install --quiet -e '.[dev,faiss]' || .venv/bin/pip install --quiet -e '.[dev]'
fi

cat <<EOF

Installed in $DIR

  cd $DIR
  make test                 # run every example from the book
  make search Q="cold start A17"
  make playground           # HiTorro playground (Java 21), or: make playground-docker
  make gbdt                 # GBDT ranker on CPU + Metal/CUDA
  make help                 # everything else
EOF
