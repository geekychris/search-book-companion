#!/usr/bin/env bash
# GBDT accelerated ranker (book chapter 7): train, generate scorers, verify
# against XGBoost, and benchmark the CPU, Metal and CUDA backends.
#
#   ./run.sh                 CPU + whichever GPU backend is detected (default)
#   ./run.sh --cpu           CPU only
#   ./run.sh --metal         Metal only (Apple Silicon)
#   ./run.sh --cuda          CUDA only (NVIDIA GPU, nvcc on PATH)
#   ./run.sh --all           CPU, Metal and CUDA (unavailable ones are skipped with a reason)
#
# Options:
#   --quick                  benchmark 100K and 1M items only (skip 5M)
#   --sizes 100000,1000000   item counts to benchmark (default 100000,1000000,5000000)
#   --threads N              CPU threads for the parallel CPU scorer (default: all cores)
#   --retrain                retrain the model even if one exists
#   --scorched               also build the Rust gRPC server and run its unit tests
#   --cuda-compile-check     compile the CUDA code with nvcc inside Docker
#                            (nvidia/cuda devel image, ~10 GB; no GPU needed, nothing is run)
#   CUDA_ARCH=sm_90 ./run.sh --cuda   pass -arch to nvcc (default: nvcc's default)
#
# Everything is built and written under external/.work/ (gitignored).
# Results: external/.work/gbdt-out/results/  (summary.txt is the headline)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT="$(dirname "$HERE")"
WORK="$EXT/.work"
SRC="$WORK/gbdt-src"
OUT="$WORK/gbdt-out"
PY="$WORK/venv-gbdt/bin/python"
H="$HERE/harness"
CUDA_IMAGE="nvidia/cuda:12.6.3-devel-ubuntu22.04"

WANT_CPU=0 WANT_METAL=0 WANT_CUDA=0 EXPLICIT=0
SIZES="100000,1000000,5000000"
THREADS="$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 4)"
RETRAIN=0 SCORCHED=0 CUDA_CHECK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --cpu) WANT_CPU=1; EXPLICIT=1 ;;
    --metal) WANT_METAL=1; EXPLICIT=1 ;;
    --cuda) WANT_CUDA=1; EXPLICIT=1 ;;
    --all) WANT_CPU=1; WANT_METAL=1; WANT_CUDA=1; EXPLICIT=1 ;;
    --quick) SIZES="100000,1000000" ;;
    --sizes) shift; SIZES="$1" ;;
    --threads) shift; THREADS="$1" ;;
    --retrain) RETRAIN=1 ;;
    --scorched) SCORCHED=1 ;;
    --cuda-compile-check) CUDA_CHECK=1 ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

# ---- detect backends ----------------------------------------------------
HAVE_METAL=0 HAVE_CUDA=0 WHY_METAL="" WHY_CUDA=""
if [ "$(uname -s)" = Darwin ] && command -v clang++ >/dev/null; then HAVE_METAL=1
else WHY_METAL="needs macOS with a Metal GPU and clang++ (Xcode command-line tools)"; fi
if ! command -v nvcc >/dev/null; then WHY_CUDA="nvcc not on PATH (install the CUDA toolkit)"
elif ! nvidia-smi -L >/dev/null 2>&1; then WHY_CUDA="nvcc found but nvidia-smi sees no GPU/driver"
else HAVE_CUDA=1; fi
if [ "$EXPLICIT" = 0 ]; then WANT_CPU=1; WANT_METAL=$HAVE_METAL; WANT_CUDA=$HAVE_CUDA; fi
if [ "$WANT_METAL" = 1 ] && [ "$HAVE_METAL" = 0 ]; then echo "SKIP metal: $WHY_METAL"; WANT_METAL=0; [ "$EXPLICIT" = 1 ] && [ "$WANT_CPU$WANT_CUDA" = 00 ] && exit 1; fi
if [ "$WANT_CUDA" = 1 ] && [ "$HAVE_CUDA" = 0 ]; then echo "SKIP cuda: $WHY_CUDA"; WANT_CUDA=0; [ "$EXPLICIT" = 1 ] && [ "$WANT_CPU$WANT_METAL" = 00 ] && [ "$CUDA_CHECK" = 0 ] && exit 1; fi
command -v cc >/dev/null || { echo "cc not found (install Xcode command-line tools / build-essential)" >&2; exit 1; }

T_START=$(date +%s)
step() { printf '\n== %s ==\n' "$*"; }
mkdir -p "$OUT/results" "$OUT/bin"
RES="$OUT/results"
rm -f "$RES"/*.log "$RES"/*.f32 "$RES"/*.i32

# ---- 1. sources and venv --------------------------------------------------
[ -d "$SRC/.git" ] && [ -x "$PY" ] || "$HERE/get.sh"

{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "upstream: $(git -C "$SRC" rev-parse --short HEAD)"
  echo "machine: $(uname -sm); $(sysctl -n machdep.cpu.brand_string 2>/dev/null || grep -m1 'model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2); $THREADS threads"
  echo "cc: $(cc --version | head -1)"
  echo "python: $("$PY" -c 'import sys,xgboost;print(sys.version.split()[0], "xgboost", xgboost.__version__)')"
  echo "backends: cpu=$WANT_CPU metal=$WANT_METAL cuda=$WANT_CUDA; sizes=$SIZES"
} | tee "$RES/env.txt"

# ---- 2. train -------------------------------------------------------------
if [ "$RETRAIN" = 1 ] || [ ! -f "$OUT/models/model.ubj" ]; then
  step "1/6 train the example XGBoost model (500 trees, depth 6, binary:logistic)"
  (cd "$SRC/examples/train" && "$PY" run_gbdt_example.py --standalone --no-search --model-dir "$OUT/models") \
    | grep -E 'Model saved|AUC-ROC|merchants,' || true
else
  step "1/6 reuse trained model $OUT/models/model.ubj (--retrain to redo)"
fi

# ---- 3. generate ----------------------------------------------------------
step "2/6 generate C, CUDA and Metal scorers (5 user + 10 item features)"
GEN=( -m cuda_codegen generate --model "$OUT/models/model.ubj" --metadata "$OUT/models/training_result.json"
      --output "$OUT/gen" --user-features 5 --library )
(cd "$SRC/python" && "$PY" "${GEN[@]}" >/dev/null && "$PY" "${GEN[@]}" --metal >/dev/null)
echo "generated: $(cd "$OUT/gen" && ls | tr '\n' ' ')"
echo "trained model:   $(grep -c 'return -\?[0-9]' "$OUT/gen/scoring_split_core.h") leaves in 500 trees"
echo "committed model: $(grep -c 'return -\?[0-9]' "$SRC/examples/generated/scoring_split_core.h") leaves in 500 trees (upstream examples/generated, used for the README numbers)"

# ---- 4. upstream verifier -------------------------------------------------
step "3/6 upstream verify.py: generated C vs XGBoost predict (5% NaN)"
for mode in "" "--user-features 5" "--user-features 5 --topk 100"; do
  # shellcheck disable=SC2086
  r=$(cd "$SRC/python" && "$PY" -m cuda_codegen verify --model "$OUT/models/model.ubj" \
        --metadata "$OUT/models/training_result.json" --n-samples 10000 $mode 2>&1) || { echo "$r"; exit 1; }
  printf '  %-28s %s %s\n' "${mode:-full-vector}" "$(echo "$r" | grep -E -o 'PASSED|FAILED')" \
    "$(echo "$r" | grep -E 'Max diff|Index agreement' | tr -s ' ' | tr '\n' ' ')"
done | tee "$RES/verify.txt"

# ---- 5. shared data -------------------------------------------------------
NMAX=$(echo "$SIZES" | tr ',' '\n' | sort -n | tail -1)
if [ ! -f "$OUT/data/meta.txt" ] || [ "$OUT/models/model.ubj" -nt "$OUT/data/meta.txt" ] \
   || [ "$(cut -d' ' -f1 "$OUT/data/meta.txt")" -lt "$NMAX" ]; then
  step "4/6 make test data and the XGBoost reference"
  "$PY" "$H/make_data.py" "$OUT/models/model.ubj" "$SRC/examples/train" "$OUT/data" --n-items "$NMAX"
else
  step "4/6 reuse test data in $OUT/data"
fi

# ---- 6. backends ----------------------------------------------------------
COMMITTED="$SRC/examples/generated"
FAIL=0
run_logged() { local log="$1"; shift; "$@" 2>&1 | tee -a "$log"; return "${PIPESTATUS[0]}"; }
# upstream bench output -> RESULT lines (summary.py reads only RESULT lines)
upstream_cpu() {  # $1 bin  $2 n
  "$1" -n "$2" -w 1 -i 2 | awk -v n="$2" '
    /Full scoring:/      {print "RESULT backend=cpu-1thread model=committed op=upstream-bench-score n=" n " k=0 ms=" $3 " mitems_s=" n/$3/1000}
    /Score \+ top-100/   {print "RESULT backend=cpu-1thread model=committed op=upstream-bench-score+qsort n=" n " k=100 ms=" $5 " mitems_s=" n/$5/1000}'
}
upstream_gpu() {  # $1 bin  $2 backend  $3 n
  "$1" -n "$3" | awk -v n="$3" -v b="$2" '
    /score_user\(\):|Full scoring:/ {for(i=1;i<=NF;i++) if($i=="ms"){ms=$(i-1)}; print "RESULT backend=" b " model=committed op=upstream-bench-score n=" n " k=0 ms=" ms " mitems_s=" n/ms/1000}
    /score_user_topk\(\):|top-100/  {for(i=1;i<=NF;i++) if($i=="ms"){ms=$(i-1)}; print "RESULT backend=" b " model=committed op=upstream-bench-fused-topk n=" n " k=100 ms=" ms " mitems_s=" n/ms/1000}'
}

if [ "$WANT_CPU" = 1 ]; then
  step "5/6 CPU: generated C, 1 thread and $THREADS threads"
  for m in trained committed; do
    g="$OUT/gen"; [ $m = committed ] && g="$COMMITTED"
    cc -O2 -w -I "$g" -I "$H" "$H/cpu_harness.c" -o "$OUT/bin/cpu_harness_$m" -lm -lpthread
    run_logged "$RES/cpu.log" "$OUT/bin/cpu_harness_$m" "$OUT/data" "$RES" $m "$SIZES" 3 "$THREADS" 100 || FAIL=1
  done
  cc -O2 -w -I "$COMMITTED" "$COMMITTED/scoring_split_bench.c" -o "$OUT/bin/upstream_bench_cpu" -lm
  for n in ${SIZES//,/ }; do run_logged "$RES/cpu.log" upstream_cpu "$OUT/bin/upstream_bench_cpu" "$n"; done
fi

if [ "$WANT_METAL" = 1 ]; then
  step "5/6 Metal: Apple GPU, one thread per item, unified memory"
  for m in trained committed; do
    g="$OUT/gen"; [ $m = committed ] && g="$COMMITTED"
    clang++ -O2 -std=c++17 -fobjc-arc -w -I "$g" -I "$H" "$H/metal_harness.mm" \
      -framework Metal -framework Foundation -o "$OUT/bin/metal_harness_$m"
    run_logged "$RES/metal.log" "$OUT/bin/metal_harness_$m" "$OUT/data" "$RES" $m "$SIZES" 20 100 || FAIL=1
  done
  clang++ -O2 -std=c++17 -fobjc-arc -w -I "$COMMITTED" "$COMMITTED/scoring_split_bench_metal.mm" \
    -framework Metal -framework Foundation -o "$OUT/bin/upstream_bench_metal"
  for n in ${SIZES//,/ }; do run_logged "$RES/metal.log" upstream_gpu "$OUT/bin/upstream_bench_metal" metal "$n"; done
fi

if [ "$WANT_CUDA" = 1 ]; then
  step "5/6 CUDA: NVIDIA GPU, one thread per item, device-resident items"
  ARCH=(); [ -n "${CUDA_ARCH:-}" ] && ARCH=(-arch="$CUDA_ARCH")
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader | tee -a "$RES/cuda.log"
  for m in trained committed; do
    g="$OUT/gen"; [ $m = committed ] && g="$COMMITTED"
    nvcc -O2 "${ARCH[@]}" -w -I "$g" -I "$H" "$H/cuda_harness.cu" -o "$OUT/bin/cuda_harness_$m"
    run_logged "$RES/cuda.log" "$OUT/bin/cuda_harness_$m" "$OUT/data" "$RES" $m "$SIZES" 20 100 || FAIL=1
  done
  nvcc -O2 "${ARCH[@]}" -w -I "$COMMITTED" "$COMMITTED/scoring_split_bench.cu" -o "$OUT/bin/upstream_bench_cuda"
  for n in ${SIZES//,/ }; do run_logged "$RES/cuda.log" upstream_gpu "$OUT/bin/upstream_bench_cuda" cuda "$n"; done
fi

if [ "$CUDA_CHECK" = 1 ]; then
  step "CUDA compile check with nvcc in Docker ($CUDA_IMAGE); nothing is executed on a GPU"
  if ! command -v docker >/dev/null; then echo "SKIP: docker not found"; else
    docker run --rm -v "$EXT":/ext -w /ext "$CUDA_IMAGE" bash -c '
      set -e; nvcc --version | tail -1; mkdir -p /tmp/o
      for m in .work/gbdt-out/gen .work/gbdt-src/examples/generated; do
        for arch in sm_80 sm_90; do
          nvcc -O2 -arch=$arch -w -I $m -I gbdt-ranker/harness gbdt-ranker/harness/cuda_harness.cu -o /tmp/o/h
          nvcc -O2 -arch=$arch -w -I $m $m/scoring_split_bench.cu -o /tmp/o/b
          echo "  compiled OK: $m ($arch): cuda_harness.cu, scoring_split_bench.cu"
        done
      done
      /tmp/o/h .work/gbdt-out/data /tmp/o trained 100000 1 100 || echo "  (expected: no GPU in the container, the binary stops at the device check)"
    ' 2>&1 | grep -E 'compiled OK|release|expected|no CUDA device' | tee "$RES/cuda-compile-check.txt"
  fi
fi

if [ "$SCORCHED" = 1 ]; then
  step "scorched: Rust gRPC server, cargo test (links upstream examples/generated)"
  command -v cargo >/dev/null || { echo "SKIP: cargo not found"; }
  if command -v cargo >/dev/null; then
    # prost-build needs protoc; use grpcio-tools' bundled protoc from the venv
    mkdir -p "$WORK/bin"
    cat > "$WORK/bin/protoc" <<'SH'
#!/usr/bin/env bash
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$HERE/venv-gbdt/bin/python"
INC="$("$PY" -c 'import grpc_tools,os;print(os.path.join(os.path.dirname(grpc_tools.__file__),"_proto"))')"
exec "$PY" -m grpc_tools.protoc -I"$INC" "$@"
SH
    chmod +x "$WORK/bin/protoc"
    (cd "$SRC/runtime" && PROTOC="$WORK/bin/protoc" CARGO_TARGET_DIR="$WORK/scorched-target" \
       cargo test --release 2>&1 | grep -E 'test result|panicked|^test .* FAILED' | tee "$RES/scorched.txt") || true
  fi
fi

# ---- 7. compare and summarise ---------------------------------------------
step "6/6 correctness and summary"
"$PY" "$H/compare.py" "$OUT/data" "$RES" trained 100 "$RES"/*.log | tee "$RES/correctness-trained.txt" || FAIL=1
"$PY" "$H/compare.py" "$OUT/data" "$RES" committed 100 --ref cpu "$RES"/*.log | tee "$RES/correctness-committed.txt" || FAIL=1
"$PY" "$H/summary.py" "$RES" | tee "$RES/summary.txt"
echo
echo "run time: $(( $(date +%s) - T_START )) s; results in $RES"
exit $FAIL
