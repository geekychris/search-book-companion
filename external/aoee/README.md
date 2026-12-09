# AOEE: posting-list encodings for graph edges (chapter 10)

This runner builds [AOEE](https://github.com/geekychris/AOEE_Attribute_object_enterprise_edition)
("Attribute Object Enterprise Edition"), a TAO-inspired in-memory cache of
typed edges held as compressed posting lists. It then runs a small demo against
AOEE's own `aoee-core` encoders that reproduces the numbers in
`ch10-matching-graphs-standing.adoc`, sections *Case study: AOEE*
(`[[ch10-aoee-encodings]]`) and the LSM/compaction subsection (`[[ch10-aoee-lsm]]`).

The book drew its figures from byte-exact re-implementations of `encoding.rs`.
This demo calls the real code at the pinned commit, so it checks both the book
and those re-implementations.

## Requirements

| Tool | Version used here | Notes |
|---|---|---|
| git | any | blobless, sparse clone |
| Rust / cargo | 1.99.0 (stable) | any recent stable should do; edition 2021 |
| Disk | ~5 MB of source, ~150 MB of build output | the upstream repo is ~690 MB because `aoee/target/` is committed; `get.sh` skips it |

No network access is needed after the first build. Nothing outside `external/.work/` is written.

## Commands

```bash
external/aoee/get.sh            # clone at the pinned SHA (external/versions.env) into external/.work/aoee-src
external/aoee/run.sh            # build aoee-core + the demo, run it (calls get.sh if needed)
external/aoee/run.sh --tests    # also run aoee-core's own unit tests
```

Output also goes to `external/.work/results/aoee.txt`.

**Run time** (Apple M4 Max): about 30 s for the first build, then under 2 s.
`--tests` adds about 7 s.

## What the demo shows, and what it measured

The demo source is `demo/src/main.rs`. It depends on `aoee-core` by path and on
nothing else from AOEE. Each section prints the book's figure next to AOEE's.

| # | ch10 claim | Book | Measured (AOEE `ad26c93`) |
|---|---|---|---|
| 1 | Eight-ID list `1000 … 70000`, bytes per encoding (figure `ch10-fig-aoee-encodings`) | SmallVec 64, DeltaVarint 14, BlockPacked 30, Roaring 40 | **64 / 14 / 30 / 40**, with the DeltaVarint bytes `08 E8 07 05 02 03 28 FA 01 D4 7A 88 9E 03` exactly as in the figure |
| 2 | Selection rule: <128 SmallVec, 128–4,096 inclusive DeltaVarint, >4,096 Roaring if density >1% or len >100,000, else BlockPacked | as stated | confirmed at 127, 128, 4,096, 4,097 dense or sparse, and 100,001 |
| 3a | 10,000 random IDs, mean gap 1: BlockPacked | 0.14 B/edge | **0.14** |
| 3b | mean gap 100: BlockPacked vs DeltaVarint | 1.21 vs 1.28 | **1.21 vs 1.28** |
| 3c | Roaring in the density band (gaps 16–100) | ~2.0 | **1.99–2.01** |
| 3d | Roaring with bitmap containers | 0.82 below a gap of ~10 | 0.82 at gaps 1–4, but **1.19 at gap 8 and 1.53 at gap 10** (see DISCREPANCIES) |
| 3e | BlockPacked never larger than DeltaVarint at n = 10,000 | never | larger by **up to 0.017 B/edge** at gaps 48–64 (see DISCREPANCIES) |
| 3f | Roaring worse than 8-byte IDs for very sparse lists | above a gap of ~150,000 | **8.50 B/edge at gap 150,000** (7.89 at 100,000) |
| 4 | 1,000 friends with time-ordered generated IDs over five years (seed 7) | DeltaVarint 5.0, BlockPacked 4.5 | **5.01 / 4.54**. The same list as dense ordinals in a 1M-user shard: 1.88 / 1.65, which is the "1–2 bytes/edge" that `CAPACITY_PLANNING.md` assumes |
| 5 | Roaring keeps only the low 32 bits, so IDs ≥ 2^32 come back wrong; tests pass because they use small IDs | as stated | confirmed end to end. 5,000 consecutive Post IDs go through `PostingList::from_ids_compacted` and come back from `neighbors()` with the type bits stripped (`0x0001000000000001` → `0x1`). The same happens for 5,000 IDs in the `IdGenerator` layout. Small sequential IDs round-trip. |
| 6 | Steady state: one-at-a-time adds give DeltaVarint segments of ≤ 4,096 IDs; BlockPacked or Roaring appear only when one compaction sees more than 4,096 IDs (after a cache-miss load) | as stated | 20,000 edges added one at a time under the shard's rule (`buffer_len > 256` → `compact`) give **5 DeltaVarint segments, largest 4,096, 1.08 B/edge**. The same edges loaded at once and compacted give **one Roaring segment at 2.01 B/edge**, so the cache-miss path nearly doubles memory for this list. |
| – | Test count: about 200 Rust tests | ~200 | `aoee-core` alone has 146 (145 unit + 1 doctest), all passing; the other crates were not built |

Random data uses Rust's `StdRng` with seed 7. The book used another generator,
so values that depend on the draw (3b–3f, 4) can differ in the second decimal.
The exact values (1, 2, 3a, 5) do not depend on the generator.

## Not reproduced here

- The right panel of figure `ch10-fig-aoee-costs` (merge vs binary-search vs
  galloping step counts: 997,779 / 3,797 / 4,987). AOEE's set operations don't
  count steps, and the book's numbers come from its own model of the algorithms.
- The server, Java client, Spring proxy and React UI. Only `aoee-core` is built,
  because the encodings live there.

## Files

- `get.sh`: blobless, sparse clone of the pinned commit, skipping the committed `aoee/target/`
- `run.sh`: builds and runs the demo; `--tests` runs aoee-core's tests
- `demo/`: a standalone Cargo crate (`aoee-encodings-demo`) with its own `[workspace]`
  and `Cargo.lock`. Its target directory is `external/.work/aoee-target`.
