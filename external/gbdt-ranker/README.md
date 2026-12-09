# GBDT accelerated ranker: CPU, Metal and CUDA scoring (chapter 7)

This runner drives [gbdt_accelerated_ranker_framework](https://github.com/geekychris/gbdt_accelerated_ranker_framework),
the case study in `ch07-ranking-features.adoc`, end to end:

1. train the example XGBoost model (500 trees, depth 6, `binary:logistic`, 15 features);
2. generate the C, CUDA and Metal scorers with the project's code generator;
3. check them against XGBoost, with the project's `verify.py` and with a stricter
   cross-backend harness that also checks the GPU scorers;
4. benchmark items per second on each backend, both for "score every candidate" and for
   "score every candidate, then take the top K";
5. optionally build and test `scorched`, the Rust gRPC server.

Book sections it exercises: `[[ch07-gbdt-hardware]]` (GBDTs on modern hardware),
`[[ch07-gbdt-gpu]]`, `[[ch07-gbdt-framework]]` (the case study, including its
throughput table), and `[[ch07-score-everything]]` / `[[ch07-capacity]]` (the
ad-serving "score every eligible item" pattern and its capacity arithmetic).

## Commands

```bash
external/gbdt-ranker/get.sh              # clone at the pinned SHA, create the Python venv
external/gbdt-ranker/run.sh              # CPU + detected GPU backend (Metal on a Mac, CUDA with nvcc + a GPU)
external/gbdt-ranker/run.sh --cpu        # CPU only
external/gbdt-ranker/run.sh --metal      # Metal only
external/gbdt-ranker/run.sh --cuda       # CUDA only
external/gbdt-ranker/run.sh --all        # all three; any unavailable backend is skipped with the reason
```

Options: `--quick` (100K and 1M items only), `--sizes 100000,1000000,…`,
`--threads N`, `--retrain`, `--scorched` (build the Rust server and run its
tests), `--cuda-compile-check` (compile all CUDA code with nvcc in Docker; no
GPU needed). To pass `-arch` to nvcc, set it in the environment, e.g. `CUDA_ARCH=sm_90 ./run.sh --cuda`.

All output goes to `external/.work/gbdt-out/` (gitignored). The headline is
`results/summary.txt`. Correctness is in `results/correctness-*.txt` and the raw
measurements are in `results/*.log`, one `RESULT …` line each.

## Requirements

| | Needed for | Version used here |
|---|---|---|
| git, a C compiler (`cc`) | everything | Apple clang 21.0 |
| uv (or python3 ≥ 3.10 with venv) | training, code generation, verification | uv 0.6.14, Python 3.12.11 |
| Python packages (pinned in `external/versions.env`, installed into `external/.work/venv-gbdt`) | | numpy 2.2.6, xgboost 3.0.2, scikit-learn 1.6.1, pandas 2.2.3, requests, grpcio-tools |
| macOS + Apple GPU + clang++ | `--metal` | macOS (Darwin 27), Apple M4 Max |
| NVIDIA GPU, driver, CUDA toolkit (nvcc) | `--cuda` | **not available here**; see the CUDA section |
| cargo | `--scorched` | Rust 1.99.0 |
| Docker | `--cuda-compile-check` | Rancher Desktop, image `nvidia/cuda:12.6.3-devel-ubuntu22.04` (~10 GB) |

**Xcode's offline Metal compiler is not needed.** `xcrun metal` fails on this
machine ("missing Metal Toolchain"), but the generated header embeds the shader
source and compiles it at run time with `MTLDevice newLibraryWithSource`. That
takes 0.2 to 0.9 s, once per process. Only the upstream's optional
`make -f Makefile.metal metallib` target needs `xcodebuild -downloadComponent MetalToolchain`.

**protoc for `--scorched`.** Homebrew's `protoc` on this machine is broken (it
can't find its abseil dylib). The runner doesn't touch it. It points
`PROTOC` at a shim around `grpcio-tools`' bundled protoc in the venv.

## Run time (Apple M4 Max, 16 cores)

| Step | Time |
|---|---|
| `get.sh` (clone + venv, first time) | ~20 s |
| train | 8 s |
| generate + `verify.py` × 3 | 6 s |
| test data (5M items) + XGBoost reference | 3 s |
| CPU benchmarks (both models, 3 sizes, 1 and 16 threads, upstream bench) | ~120 s; the trained model at 5M on one thread is 9 s per pass |
| Metal benchmarks | ~10 s |
| `--scorched` | ~30 s cold, a few seconds warm |
| `--cuda-compile-check` | ~15 s once the image is present (the first pull is ~10 GB) |
| **whole `run.sh --scorched --cuda-compile-check`** | **183 s** |

`--quick` takes about 60 s, including retraining.

## Two models, and why

The upstream README's benchmark table, which ch07 reproduces, was measured on
the scorers committed in `examples/generated/`. That model file isn't in the
repository, and **retraining with the repository's documented command does not
reproduce it.** The fresh model has 7,180 leaves against the committed model's 2,036, and a mean
leaf depth of 4.6 against 2.5. This was tried with XGBoost 2.0.3, 2.1.4 and 3.0.2, and with
the hyperparameter search (which picks 600 trees). The runner therefore benchmarks both:

- **committed**: the upstream's pre-generated scorers. These reproduce the
  book's table and are checked against the CPU C scorer, since there is no model file to run XGBoost on.
- **trained**: the model this runner trains with
  `run_gbdt_example.py --standalone --no-search`. Every backend is checked against XGBoost's own predictions on this model.

## How each backend parallelises scoring

No backend parallelises across trees. Every path is **one thread per item, each thread walking all 500 trees**:
the trees are compiled to nested `if`/`else` with constants inlined, so there is
no tree data structure to split. The backends differ in where the items live,
what moves per request, and how the top K is chosen.

| | Generated C (`scoring_split_core.h`) | Metal (`scoring_split_metal_core.h`) | CUDA (`scoring_split_core.cuh`) |
|---|---|---|---|
| Unit of parallelism | none upstream: `score_user_cpu` loops over items on one thread. This harness adds **one pthread per contiguous slice of items** (`harness/cpu_harness.c`) | `score_kernel`: **one GPU thread per item**, `dispatchThreads` over N, threadgroups of 256 | `score_kernel<<<⌈N/256⌉, 256>>>`: **one CUDA thread per item** |
| Per thread | build the 15-float `[user ‖ item]` vector, `score_all_trees`, sigmoid | same, in registers | same, in registers |
| Where items live | host memory | `MTLResourceStorageModeShared` buffer: unified memory, so `load_items` is a memcpy and nothing crosses PCIe | **device-resident** `d_items`, copied H→D once by `load_items` |
| Per request in | nothing to copy | 20-byte user vector written into a shared buffer | 20-byte user vector, `cudaMemcpy` H→D |
| Per request out (score all) | – | N floats, memcpy from the shared buffer | N floats D→H over PCIe (4 MB at 1M items) |
| Top K | upstream: `qsort` of all N (and so is `scorched`). This harness: a K-element min-heap per thread, then a merge | **fused `score_topk_kernel`**, see below | same fused kernel |

**The on-device top K** (`[[ch07-gbdt-framework]]`, "Top-K on the device").
The grid is `min(⌈N/256⌉, 4096)` blocks of 256 threads. Each block walks a
contiguous range of items in batches of 256: every thread scores one item into
shared or threadgroup memory, then, after a barrier, **thread 0 alone** merges the
batch into a sorted top-K list by binary-search insertion. Each block writes its K
candidates to global memory, and **the host copies `grid × K` candidates back and
`qsort`s them**. At 1M items and K=100 that is 390,700 candidates (3.1 MB from a
CUDA device, only 22% less than the 4 MB of all the scores), and timing that qsort alone
shows it is most of the fused kernel's cost (next section).

The ad-serving pattern of `[[ch07-score-everything]]` (score every eligible
candidate, then select) is measured three ways: the fused device top-K, "score
all on the GPU, then a host K-heap", and a 16-thread CPU with per-thread heaps.

## Results on this machine (Apple M4 Max, 12P + 4E cores, macOS)

### Correctness

- Upstream `verify.py` (generated C vs XGBoost, 10,000 samples, 5% NaN): full
  vector, split-feature and split + top-100 all **PASS**, with max diff 6e-7.
- The cross-backend harness covers 200,000 realistic items with 2% NaN, × 7 users, three of whom have
  missing *user* features (one, two, and all five). `verify.py` never exercises that case
  (ch07 notes it). **CPU and Metal both PASS against XGBoost, with max |diff| 7.2e-7 for every
  user**, NaN users included. The top-100 lists are valid top-K sets. On the committed model, Metal matches the C scorer to 5.4e-7.
- `--cuda-compile-check`: nvcc 12.6 compiles `cuda_harness.cu` and the upstream
  `scoring_split_bench.cu` for both models at sm_80 and sm_90. The binary starts and
  stops cleanly at the device check because the container has no GPU.
- `--scorched`: 41 Rust unit tests, **40 pass**. `ffi::tests::model_info_matches_expected_dimensions`
  fails because it still expects the older 300-tree, 39-feature model that
  `docs/CUDA_CODEGEN.md` describes (ch07's note (3) mentions it). The committed header has 500 trees and 15 features.

### Throughput vs the book (ms per request; M items/s)

From `results/summary.txt`, user 0 scored against the first N resident items:

| Measurement | N | Book (repo README) | Committed, upstream bench | Committed, harness | Trained, harness |
|---|---:|---:|---:|---:|---:|
| CPU, 1 thread | 100K | 15 ms (6.7M/s) | 16.1 ms | 15.4 ms (6.5M/s) | 186 ms (0.54M/s) |
| CPU, 1 thread | 1M | 154 ms (6.5M/s) | 157 ms | 155 ms (6.5M/s) | 1,805 ms (0.55M/s) |
| CPU, 1 thread | 5M | 765 ms (6.5M/s) | 797 ms | 781 ms (6.4M/s) | 9,052 ms (0.55M/s) |
| CPU, 16 threads | 1M | "about 10 to 13 ms" on 16 cores (ch07-capacity, ideal) | – | 17.4 ms (57.6M/s) | 214 ms (4.7M/s) |
| CPU, 16 threads | 5M | – | – | 71 ms (70M/s) | 834 ms (6.0M/s) |
| CPU top-100 | 1M | 228 ms (1 thread, score + qsort) | 236 ms | 18.6 ms (16 threads + heap) | 181 ms |
| CPU top-100 | 5M | 1,186 ms | 1,238 ms | 83 ms | 825 ms |
| **Metal**, score all | 100K | 0.47 ms (213M/s) | 0.58 ms | **0.48 ms (206M/s)** | 1.55 ms (64M/s) |
| **Metal**, score all | 1M | 2.9 ms (346M/s) | 2.83 ms | **2.81 ms (356M/s)** | 13.6 ms (74M/s) |
| **Metal**, score all | 5M | 13 ms (376M/s) | 14.5 ms | **13.1 ms (382M/s)** | 67 ms (74M/s) |
| Metal, fused device top-100 | 1M | 53 ms | 57 ms | 54 ms | 52 ms |
| Metal, fused device top-100 | 5M | 47 ms | 52 ms | 44 ms | 61 ms |
| Metal, score all + host heap top-100 | 1M | – | – | **3.35 ms** | 14.1 ms |
| Metal, score all + host heap top-100 | 5M | – | – | **16.3 ms** | 70 ms |
| CUDA | – | 50–300M/s (hardware not stated) | not run | not run | not run |

Run-to-run variation is a few percent. Metal context creation, including the shader
compile, takes 0.2 to 0.9 s once per process and is not in these numbers.

### What the numbers say

1. **The book's table reproduces on this machine, for the committed model.** CPU and Metal
   are within about 5% at every size, and so is the odd top-100 result where 5M (44 to 52 ms)
   is faster than 1M (54 to 57 ms).
2. **The same pipeline retrained gives a 3.5× larger model that is 12× slower on CPU and
   5× slower on Metal.** The CPU cliff is the instruction cache: the trained scorer's
   code is 217 KB against the committed scorer's 114 KB, and an M4 performance core
   has a 192 KB L1 instruction cache. This is ch07's "the instruction cache, not the arithmetic,
   is the limit" (`[[ch07-gbdt-why-slow]]`), measured. The capacity arithmetic in
   `[[ch07-capacity]]` scales from the committed model's rates, so it is optimistic
   for an ordinary 500-tree, depth-6 model (see `../DISCREPANCIES.md`).
3. **Metal is 55 to 60× one CPU thread and about 6× sixteen CPU threads** for the
   committed model; for the trained model it is 133× one thread and 12 to 16× sixteen threads. The GPU
   degrades more gracefully than the CPU as the model grows, because it has no comparable instruction-cache cliff.
4. **The fused top-K is the slow path, and the host merge is most of why.** Timing
   only the host `qsort` of `grid × K` candidates gives 30 ms at 1M and 32 ms at 5M (K=100),
   and about 350 ms at K=1000, which is essentially all of the measured 342 ms. The grid is
   3,907 blocks at 1M and capped at 4,096 at 5M, so the merge costs the same at
   both sizes. On unified memory, "score all, then a host K-heap" is 16× faster than the
   fused kernel at 1M (3.35 vs 54 ms). That is the "simply scoring to a buffer" alternative ch07 suggests.
5. **Ties at the top.** The scorers return post-sigmoid float32 probabilities. For
   this fraud model the top 1,000 items of a user have only 23 to 52 distinct scores
   (many at 0.999998x), so the top 100 is decided among ties: 135 items are ≥ the
   100th score for user 0. Ranking on the raw margin, before the sigmoid, would keep the order.

## Running CUDA (not run on this machine)

There is no NVIDIA GPU here, so **the CUDA path has been compiled but not run**.
On a CUDA machine:

```bash
nvidia-smi                          # driver loaded, GPU visible
nvcc --version                      # CUDA toolkit on PATH
CUDA_ARCH=sm_89 external/gbdt-ranker/run.sh --cuda      # or --all; sm_80 A100, sm_86/89 RTX 30/40, sm_90 H100
```

Requirements:

- Linux (or WSL2) with an NVIDIA GPU, any architecture nvcc still targets. CUDA 12.x
  supports Maxwell (sm_50) and newer; CUDA 13 drops pre-Turing GPUs.
- NVIDIA driver new enough for the toolkit, for CUDA 12.x a 525-series or later driver.
  `nvidia-smi` must list the GPU.
- CUDA toolkit 12.x with `nvcc` on `PATH`. 12.6 is what the compile check uses.
- About 300 MB of GPU memory for 5M items: 200 MB of items, 20 MB of scores, and the top-K buffers.
- Python, uv and a C compiler, as for the CPU path.

`run.sh --cuda` compiles `harness/cuda_harness.cu` against both models' `.cuh`
and the upstream `scoring_split_bench.cu`. It checks CUDA scores and top-K against
XGBoost the same way as Metal, and adds CUDA rows to `summary.txt`. Expected output, in shape:

```
INFO backend=cuda device="NVIDIA ..." sm=8.9 sms=... mem_gb=...
RESULT backend=cuda model=trained op=load-items n=1000000 ...
RESULT backend=cuda model=trained op=score n=1000000 k=0 ms=... mitems_s=...
RESULT backend=cuda model=trained op=fused-device-topk n=1000000 k=100 ...
...
--- Correctness vs XGBoost (trained model, 200,000 items x 7 users, tolerance 1e-05) ---
  cpu    PASS  max |diff| 7.15e-07 ...
  cuda   PASS  max |diff| ~1e-06 ...
```

The book quotes 50–300M items/s for the committed model without naming the
hardware. Expect the trained model to be several times slower, as it is on Metal. On a
discrete GPU, `score` includes a 4 MB device-to-host copy at 1M items, which
the fused top-K mostly does *not* avoid (3.1 MB). Compare the two `top-K` rows
before concluding that the fused kernel is better. Run time on a CUDA machine
should be about the same as here: the CPU benchmarks dominate.

## Files

- `get.sh`: clone at the pinned SHA, create `external/.work/venv-gbdt`
- `run.sh`: the pipeline above
- `harness/make_data.py`: shared test data (5M realistic items, 7 users including NaN users) and the XGBoost reference
- `harness/common.h`: data loading, timing, O(N log K) heap top-K, `RESULT` lines
- `harness/cpu_harness.c`: 1-thread and T-thread CPU scoring with the generated C
- `harness/gpu_harness.inc`: the GPU body shared by `metal_harness.mm` and `cuda_harness.cu`
- `harness/compare.py`: correctness against XGBoost (or against the C scorer); throughput table
- `harness/summary.py`: the book-vs-measured table

The upstream sources are used unchanged. All generated code and binaries are written under `external/.work/`.
