# Book claims vs measured results: external/ case studies

Places where running the case-study projects gives a different result from
what the book says, or where it settles one of the book's "To be verified"
notes. The book has not been edited. Each entry gives the book file and
section, the claim, the measured result and the machine.

**Machine for every entry:** Apple M4 Max (12 performance + 4 efficiency cores,
128 GB), macOS (Darwin 27.0), Apple clang 21.0, Rust 1.99.0, Python 3.12.11 with
xgboost 3.0.2. Runs from 2026-12-09.
**Upstream commits:** gbdt_accelerated_ranker_framework `f2460b0`, AOEE `ad26c93`
(see `versions.env`). Reproduce with `gbdt-ranker/run.sh` and `aoee/run.sh`.

---

## Chapter 7: `book/chapters/ch07-ranking-features.adoc`

### 1. The throughput figures hold only for the committed example scorers, which the documented training command does not reproduce

- **Sections:** `[[ch07-gbdt-framework]]` ("Reported throughput" table), `[[ch07-capacity]]`, and the summary in the cascade section ("about 6 million items per second on CPU and hundreds of millions per second on GPU for its example model").
- **Claim:** CPU, 1 thread: 6.5M items/s; Metal: 213/346/376M items/s at 100K/1M/5M, for "the example model (500 trees, 15 features…)". `[[ch07-capacity]]` adds that the rates "were measured on a 500-tree model whose training default is depth 6 (so up to 500 × 6 = 3,000 node tests per item)" and scales them to depth 8 by × 6/8.
- **Measured:**
  - The pre-generated scorers committed in `examples/generated/` **reproduce the table**: CPU 154.6 ms at 1M (6.5M/s), Metal 0.48 / 2.81 / 13.1 ms (206 / 356 / 382M/s).
  - Retraining with the repository's own documented command (`run_gbdt_example.py --standalone`, default 500 trees, depth 6) gives a **different and much larger model**: 7,180 leaves against 2,036, and a mean leaf depth of 4.6 against 2.5. The same model came out with XGBoost 2.0.3, 2.1.4 and 3.0.2. The hyperparameter-search path gives 600 trees. The model file behind `examples/generated/` is not in the repository.
  - The fresh model scores at **0.55M items/s on one CPU thread (12× slower) and 74M items/s on Metal (4.7× slower)**, and verifies against XGBoost (max |diff| 7e-7).
  - The CPU cliff is the instruction cache. The fresh scorer's `__text` is 217 KB; the committed one is 114 KB. An M4 performance core's L1 instruction cache is 192 KB.
  - The committed model averages about 4 leaves per tree, so its rates reflect roughly 1,250 node tests per item, not "up to 3,000".
- **Impact:** the per-unit rates in the `[[ch07-capacity]]` table (4.9M/s per CPU core, 260M/s per M4 Max GPU at depth 8) come from an unusually small 500-tree model. For an ordinary 500-tree, depth-6 model trained by the same code, the CPU figure is about 12× lower and the Metal figure about 5× lower before any depth scaling. The chapter's qualitative conclusions hold more strongly. The "205 cores at 100%" row would be about 2,400 (10^9 items/s ÷ (0.55M × 6/8)).

### 2. Fused top-100 on Metal: the timings are confirmed, but the bottleneck is mostly the host merge (settles NOTE (1))

- **Section:** `[[ch07-gbdt-framework]]`: "the fused top-100 on Metal (53 ms at 1M) is far slower than plain scoring (2.9 ms), and faster at 5M than at 1M. The serial insertion by one thread per threadgroup is the likely bottleneck…", and NOTE "(1) the top-100 Metal figures (53 ms at 1M, 47 ms at 5M) and whether the grid size differs between the two runs".
- **Measured:**
  - **Timings confirmed.** Committed model, fused top-100: 54 ms at 1M and 44 ms at 5M (harness); 57 and 52 ms (upstream bench driver).
  - **Grid size.** `grid = min(⌈N/256⌉, TOPK_MAX_BLOCKS = 4096)`: 3,907 threadgroups at 1M and 4,096 (capped) at 5M. Nearly the same, so both runs produce about 400K candidates.
  - **The host merge dominates.** The host copies `grid × K` candidates back and `qsort`s them. Timing that qsort alone on this machine gives 30 ms (390,700 candidates, 1M) and 32 ms (409,600, 5M), more than half of each total. At K=1000 the qsort alone takes about 350 ms against 342 ms measured end to end, essentially all of it.
  - The serial insertion still costs something (the remaining 12 to 24 ms), but a parallel selection on the device would leave the larger cost untouched unless the merge also changes.
  - The alternative the chapter suggests, "simply scoring to a buffer", measures **3.35 ms at 1M and 16.3 ms at 5M**: score everything on Metal, then a K-element heap on the host. That is 16× faster than the fused kernel at 1M on unified memory.

### 3. The fused top-K saves little transfer at its default grid

- **Section:** `[[ch07-gbdt-framework]]`, "Top-K on the device": "Returning a million scores to the host to sort them would waste the transfer saved on the input."
- **Measured (from the generated code; CUDA not run):** at 1M items and K=100, the fused CUDA kernel copies 3,907 × 100 × (4-byte score + 4-byte index) = **3.1 MB** device-to-host, against **4.0 MB** for all one million scores, a saving of 22%. The saving grows only when N/256 is much larger than the 4,096-block cap, or when K is small.

### 4. Sixteen-core CPU estimate

- **Section:** `[[ch07-capacity]]`: "Spreading one request across 16 cores brings it to about 10 to 13 ms."
- **Measured:** 16 pthreads, each scoring a contiguous slice with the committed scorer: **17.4 ms for 1M items** (57.6M/s, 8.9× one thread). The M4 Max's 16 cores are 12 performance and 4 efficiency, and the efficiency cores are slower. With the fresh model the time is 214 ms. The book's figure is labelled ideal; on this hardware 17.4 ms is 34 to 74% above its 10 to 13 ms.

### Notes that do not contradict the book

- "the Rust crate has about forty unit tests": there are **41; 40 pass**. `ffi::tests::model_info_matches_expected_dimensions` fails because it expects 300 trees and 13 + 26 features, the model in `docs/CUDA_CODEGEN.md`. That is further evidence for NOTE (3): the repository once shipped the larger model.
- `verify.py` never feeds NaN user features (the book notes this). The companion harness does: one, two and all five user features missing. The C and Metal scorers match XGBoost to 7e-7 in every case.
- Not in the book, but relevant to `[[ch07-score-everything]]`: the scorers return post-sigmoid float32 probabilities, and for this model the top 1,000 items of a user have only 23 to 52 distinct scores. For user 0, 135 items are ≥ the 100th score. Ranking on the raw margin would avoid the ties.
- `CUDA`: the "50–300M items/s" range was not measured here, because there is no NVIDIA GPU. All CUDA code compiles with nvcc 12.6 for sm_80 and sm_90.

---

## Chapter 10: `book/chapters/ch10-matching-graphs-standing.adoc`

Everything else in `[[ch10-aoee-encodings]]` and `[[ch10-aoee-lsm]]` reproduces
exactly against AOEE's real encoders: the 64/14/30/40-byte example with
identical bytes, the selection boundaries, 0.14 and 1.21 vs 1.28 B/edge, Roaring
at about 2.0 in the density band and above 8 from a gap of 150,000, 5.0 / 4.5 B/edge for
generated IDs, the Roaring 32-bit truncation end to end, and the steady-state
segment mix. See `aoee/README.md`.

### 5. "BlockPacked is never larger than DeltaVarint at this length"

- **Section:** `[[ch10-aoee-encodings]]`, discussion of the left panel of `ch10-fig-aoee-costs` (10,000 random sorted IDs).
- **Measured:** BlockPacked is **slightly larger** for mean gaps of about 48 to 64. Gap 64 with seed 7 gives 1.14 against 1.13 B/edge. The worst case over seeds 1–10 and gaps 32–100 is **+0.017 B/edge** (seed 2, gap 48). It is a small effect: a block's bit width is set by its largest gap, while DeltaVarint still fits most gaps of about 64 in one byte. "Never larger" should be "never meaningfully larger".

### 6. Where Roaring reaches 0.82 bytes per edge

- **Section:** `[[ch10-aoee-encodings]]`: "Below a mean gap of about 10 the containers become 8 KB bitmaps and Roaring drops to 0.82 bytes per edge."
- **Measured (AOEE's `RoaringEncoder`, portable `serialized_size`):** 0.82 at mean gaps 1, 2 and 4, but **1.19 at gap 8 and 1.53 at gap 10**. 0.82 is one bitmap container: 8,208 bytes over 10,000 IDs. That holds only while all 10,000 IDs fit in one 65,536-wide container, a mean gap of 6.5 or less. At gaps 8 to 10 the second container holds fewer than 4,096 values and stays an array. The threshold is about 6.5 for this list length, not about 10.
