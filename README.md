# Search, Discovery, and Answers: companion code

Runnable code for the book [*Search, Discovery, and Answers*](https://geekychris.github.io/search-book/):
every Python listing from the chapters, the A17 example corpus the book's running investigation uses, a small
reference search engine, a HiTorro playground, and benchmarks of the GBDT ranker (CPU, Metal and CUDA) and the AOEE
graph cache.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/geekychris/search-book-companion/main/scripts/install.sh | bash
```

or by hand:

```sh
git clone https://github.com/geekychris/search-book-companion.git
cd search-book-companion
make setup      # .venv with the examples, the sdabook engine, pytest and faiss-cpu (needs uv)
make test       # runs every example and checks the outputs the book prints
```

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/) for the examples. The playground and the external
projects need more; each section below says what.

## What is here

| Path | What it is | Start with |
|---|---|---|
| [`examples/`](examples/README.md) | One runnable script per Python listing in the book (50), grouped by chapter. Each prints, and where possible asserts, the numbers the book prints. | `make test` |
| [`corpus/a17/`](corpus/README.md) | The A17 corpus: 47 illustrative records (bulletins, incident reports, contracts, price notices) with the book's failure cases, 14 queries and graded judgments. | `corpus/README.md` |
| `src/sdabook/` | A deliberately small, transparent engine: analyzer with offsets, positional index, BM25 with per-term explanations, exact cosine scoring. | `make search Q="cold start A17"` |
| [`playground/hitorro/`](playground/hitorro/README.md) | The HiTorro engine running locally with the A17 corpus loaded, and a guided tour tied to the chapters: enrichment and NER, identifier protection, postings, keyed fetch, facets and access control. | `make playground` |
| [`external/gbdt-ranker/`](external/gbdt-ranker/README.md) | The GBDT accelerated ranker framework (chapter 7): generated C, Metal and CUDA scorers, verified against XGBoost and benchmarked for "score every candidate" ranking. | `make gbdt` |
| [`external/aoee/`](external/aoee/README.md) | The AOEE graph cache (chapter 10): its edge-list encodings and their sizes. | `make aoee` |

Run `make help` for every target.

## The sdabook engine

```sh
.venv/bin/sdabook analyze "Kaltstartfehler an der Baugruppe A17"
.venv/bin/sdabook search "why do A17 units fail in the cold" --explain
.venv/bin/sdabook dump-postings cold
```

## HiTorro playground

Needs Java 21 and Maven, or Docker.

```sh
make playground           # native: first run about 1.5 minutes, then about 15 seconds
make playground-docker    # Docker: first build about 3 minutes
```

Open http://127.0.0.1:8080 and follow [`playground/hitorro/tour.md`](playground/hitorro/tour.md). The upstream demo
app has no authentication, so the playground binds to 127.0.0.1 only. Don't expose it on a network.

## GBDT ranker on CPU, Metal and CUDA

Needs Python (uv), a C compiler, and Rust for the optional `scorched` server.

```sh
make gbdt          # CPU plus the GPU found: Metal on Apple Silicon, CUDA on NVIDIA
make gbdt-quick    # 100K and 1M items only
make gbdt-cuda     # CUDA only; needs the CUDA toolkit and an NVIDIA GPU
```

The CUDA path compiles (nvcc 12.6, sm_80 and sm_90) but has not been run on an NVIDIA GPU. See the
[README](external/gbdt-ranker/README.md) for how each backend parallelises the scoring.

## Versions and reproducibility

The external sources are pinned to exact commits in [`playground/hitorro/versions.env`](playground/hitorro/versions.env)
and [`external/versions.env`](external/versions.env). Downloads and builds go into `.work/` folders, which are not
committed. `make clean` removes them.

Where the code's real output differs from a number printed in the book, the difference is recorded rather than
hidden: see [`examples/DISCREPANCIES.md`](examples/DISCREPANCIES.md) and
[`external/DISCREPANCIES.md`](external/DISCREPANCIES.md).

All records, identifiers, scores and results in the A17 corpus are illustrative.
