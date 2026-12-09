# Runnable examples

One script for each of the 50 `[source,python]` listings in the book's chapters. Each script
keeps the book's code as close to verbatim as possible and adds only scaffolding: imports,
sample data (from `corpus/a17` where sensible), and a `main()` that prints what the book
prints. Where the book states an output, the script prints it and asserts it. If the real
output differs from the book's value, the script prints both values and does not assert the
book's. Those cases are listed in [DISCREPANCIES.md](DISCREPANCIES.md).

All records, scores and judgments are illustrative, as they are everywhere in the book.

## Running

From the repository root, after `uv venv && uv pip install -e '.[dev,faiss]'`:

```sh
.venv/bin/python examples/ch07-ranking-features/fusion.py   # one script
.venv/bin/python -m pytest tests/test_examples.py           # all of them
```

Each script names its chapter, section and book line in its header docstring.

## Scripts

| Script | Chapter | Section | Book line | Run |
|---|---|---|---|---|
| `examples/appendix-c-postings-facets/leapfrog_conjunction.py` | Postings, Scoring, Facets, and the Storage Path (`appendix-c-postings-facets`) | Iterator mechanics > A rare part number against a common term | 265 | `.venv/bin/python examples/appendix-c-postings-facets/leapfrog_conjunction.py` |
| `examples/appendix-c-postings-facets/fuzzy_valev.py` | Postings, Scoring, Facets, and the Storage Path (`appendix-c-postings-facets`) | Fuzzy search: `valev` > Levenshtein automata | 327 | `.venv/bin/python examples/appendix-c-postings-facets/fuzzy_valev.py` |
| `examples/appendix-c-postings-facets/facet_document_driven.py` | Postings, Scoring, Facets, and the Storage Path (`appendix-c-postings-facets`) | Two exact facet counters > Document-driven counting | 525 | `.venv/bin/python examples/appendix-c-postings-facets/facet_document_driven.py` |
| `examples/appendix-c-postings-facets/facet_value_driven.py` | Postings, Scoring, Facets, and the Storage Path (`appendix-c-postings-facets`) | Two exact facet counters > Value-driven counting | 552 | `.venv/bin/python examples/appendix-c-postings-facets/facet_value_driven.py` |
| `examples/appendix-d-stream-merge/heap_and_loser_tree.py` | Distributed Search and Merging Sorted Streams (`appendix-d-stream-merge`) | Three selection structures, traced by hand > Reference implementations | 219 | `.venv/bin/python examples/appendix-d-stream-merge/heap_and_loser_tree.py` |
| `examples/appendix-d-stream-merge/facet_merge_exact.py` | Distributed Search and Merging Sorted Streams (`appendix-d-stream-merge`) | Top-k hits versus exact facet totals > Exact merge by bucket key | 519 | `.venv/bin/python examples/appendix-d-stream-merge/facet_merge_exact.py` |
| `examples/appendix-e-ann-faiss/exact_topk.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | Exact top-k: the reference answer | 86 | `.venv/bin/python examples/appendix-e-ann-faiss/exact_topk.py` |
| `examples/appendix-e-ann-faiss/gpu_flat_scan.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | Exact scan on a GPU > Residency and host-to-device transfer | 134 | `.venv/bin/python examples/appendix-e-ann-faiss/gpu_flat_scan.py` |
| `examples/appendix-e-ann-faiss/ivfpq_build.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | IVF with product quantization > Building the index | 226 | `.venv/bin/python examples/appendix-e-ann-faiss/ivfpq_build.py` |
| `examples/appendix-e-ann-faiss/ivfpq_search_refine.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | IVF with product quantization > Following the query | 274 | `.venv/bin/python examples/appendix-e-ann-faiss/ivfpq_search_refine.py` |
| `examples/appendix-e-ann-faiss/classify_misses.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | IVF with product quantization > Two ways to lose a true neighbour | 316 | `.venv/bin/python examples/appendix-e-ann-faiss/classify_misses.py` |
| `examples/appendix-e-ann-faiss/ivfpq_gpu_rerank.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | IVF with product quantization > IVF-PQ on the GPU | 356 | `.venv/bin/python examples/appendix-e-ann-faiss/ivfpq_gpu_rerank.py` |
| `examples/appendix-e-ann-faiss/hnsw_search.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | Neighbour graphs > HNSW in Faiss | 403 | `.venv/bin/python examples/appendix-e-ann-faiss/hnsw_search.py` |
| `examples/appendix-e-ann-faiss/sweep_protocol.py` | Embedding Search, Faiss, and Approximate Nearest Neighbors (`appendix-e-ann-faiss`) | Accuracy and scale > Protocol | 480 | `.venv/bin/python examples/appendix-e-ann-faiss/sweep_protocol.py` |
| `examples/appendix-f-scout-implementation/overlay_resolve.py` | Scout Labs Implementation Notes (`appendix-f-scout-implementation`) | The read path as code | 83 | `.venv/bin/python examples/appendix-f-scout-implementation/overlay_resolve.py` |
| `examples/appendix-f-scout-implementation/cyk_pcfg.py` | Scout Labs Implementation Notes (`appendix-f-scout-implementation`) | CYK with a probabilistic grammar, as code | 224 | `.venv/bin/python examples/appendix-f-scout-implementation/cyk_pcfg.py` |
| `examples/ch01-corpus/incremental_sync.py` | Acquire and Maintain the Corpus (`ch01-corpus`) | Acquisition modes > Push and API connectors | 99 | `.venv/bin/python examples/ch01-corpus/incremental_sync.py` |
| `examples/ch01-corpus/minhash.py` | Acquire and Maintain the Corpus (`ch01-corpus`) | Duplicates, near-duplicates, translations, and revisions > MinHash | 420 | `.venv/bin/python examples/ch01-corpus/minhash.py` |
| `examples/ch03-postings/gallop_intersect.py` | Positional Postings and Structured Evidence (`ch03-postings`) | Boolean retrieval over postings > AND: intersection | 189 | `.venv/bin/python examples/ch03-postings/gallop_intersect.py` |
| `examples/ch03-postings/unordered_intervals.py` | Positional Postings and Structured Evidence (`ch03-postings`) | Ordered and unordered proximity | 339 | `.venv/bin/python examples/ch03-postings/unordered_intervals.py` |
| `examples/ch04-index-ranking/minimal_index.py` | Index Construction, Compression, and Lexical Ranking (`ch04-index-ranking`) | A minimal inverted index | 19 | `.venv/bin/python examples/ch04-index-ranking/minimal_index.py` |
| `examples/ch04-index-ranking/vbyte.py` | Index Construction, Compression, and Lexical Ranking (`ch04-index-ranking`) | Compressing postings > Variable-byte codes | 219 | `.venv/bin/python examples/ch04-index-ranking/vbyte.py` |
| `examples/ch04-index-ranking/wand.py` | Index Construction, Compression, and Lexical Ranking (`ch04-index-ranking`) | Top-k evaluation and safe skipping > WAND | 423 | `.venv/bin/python examples/ch04-index-ranking/wand.py` |
| `examples/ch05-dense-hybrid/exact_topk.py` | Dense, Learned Sparse, and Hybrid Retrieval (`ch05-dense-hybrid`) | Exact top-k first | 286 | `.venv/bin/python examples/ch05-dense-hybrid/exact_topk.py` |
| `examples/ch05-dense-hybrid/hnsw_search.py` | Dense, Learned Sparse, and Hybrid Retrieval (`ch05-dense-hybrid`) | Approximate nearest-neighbour indexes > HNSW: hierarchical navigable small-world graphs | 419 | `.venv/bin/python examples/ch05-dense-hybrid/hnsw_search.py` |
| `examples/ch06-query-modulation/identifier_protection.py` | Query Modulation as an Executable Pipeline (`ch06-query-modulation`) | The stage catalogue > Identifier protection | 211 | `.venv/bin/python examples/ch06-query-modulation/identifier_protection.py` |
| `examples/ch07-ranking-features/fusion.py` | Ranking at Scale and the Feature Lifecycle (`ch07-ranking-features`) | Fusing retrieval channels > A worked example: min-max, z-score and RRF | 146 | `.venv/bin/python examples/ch07-ranking-features/fusion.py` |
| `examples/ch07-ranking-features/lambdamart_lightgbm.py` | Ranking at Scale and the Feature Lifecycle (`ch07-ranking-features`) | Learning to rank > Gradient-boosted rankers in practice | 318 | `.venv/bin/python examples/ch07-ranking-features/lambdamart_lightgbm.py` |
| `examples/ch07-ranking-features/gbdt_codegen_missing.py` | Ranking at Scale and the Feature Lifecycle (`ch07-ranking-features`) | Tree ensembles on modern hardware > Case study: the GBDT accelerated ranker framework | 492 | `.venv/bin/python examples/ch07-ranking-features/gbdt_codegen_missing.py` |
| `examples/ch07-ranking-features/thompson_slot.py` | Ranking at Scale and the Feature Lifecycle (`ch07-ranking-features`) | Cold start and the third-position slot > Epsilon-greedy and Thompson sampling | 910 | `.venv/bin/python examples/ch07-ranking-features/thompson_slot.py` |
| `examples/ch07-ranking-features/point_in_time_join.py` | Ranking at Scale and the Feature Lifecycle (`ch07-ranking-features`) | The feature lifecycle > Point-in-time joins | 991 | `.venv/bin/python examples/ch07-ranking-features/point_in_time_join.py` |
| `examples/ch08b-confidential/reconstruct_postings.py` | Searching Confidential Content (`ch08b-confidential`) | What an index reveals without the documents > Worked example: reconstructing clause 7.2 of C-2291 | 89 | `.venv/bin/python examples/ch08b-confidential/reconstruct_postings.py` |
| `examples/ch09-fetch-stream/snippet_scoring.py` | Match, Fetch, Enrich, and Stream (`ch09-fetch-stream`) | Query-biased snippets > Worked example: scoring four sentences | 598 | `.venv/bin/python examples/ch09-fetch-stream/snippet_scoring.py` |
| `examples/ch09-fetch-stream/kway_merge.py` | Match, Fetch, Enrich, and Stream (`ch09-fetch-stream`) | Bulk retrieval: a million rows > Globally ordered streams need a k-way merge | 1077 | `.venv/bin/python examples/ch09-fetch-stream/kway_merge.py` |
| `examples/ch10-matching-graphs-standing/fellegi_sunter_decision.py` | Matching, Graphs, and Standing Queries (`ch10-matching-graphs-standing`) | Entity resolution > Thresholds, review bands, and asymmetric costs | 168 | `.venv/bin/python examples/ch10-matching-graphs-standing/fellegi_sunter_decision.py` |
| `examples/ch10-matching-graphs-standing/bounded_paths.py` | Matching, Graphs, and Standing Queries (`ch10-matching-graphs-standing`) | Graph storage, navigation, graph ANN, and graph features > Navigation in the A17 corpus | 559 | `.venv/bin/python examples/ch10-matching-graphs-standing/bounded_paths.py` |
| `examples/ch10-matching-graphs-standing/presearcher.py` | Matching, Graphs, and Standing Queries (`ch10-matching-graphs-standing`) | Reverse search: indexing the queries > Term extraction: what each rule must contain | 648 | `.venv/bin/python examples/ch10-matching-graphs-standing/presearcher.py` |
| `examples/ch10-matching-graphs-standing/cep_late_event.py` | Matching, Graphs, and Standing Queries (`ch10-matching-graphs-standing`) | From single records to sequences: complex event processing > Worked example: a timeline with a late event | 816 | `.venv/bin/python examples/ch10-matching-graphs-standing/cep_late_event.py` |
| `examples/ch11-discovery-ux/trie_topk.py` | Helping Users Formulate, Judge, and Explore (`ch11-discovery-ux`) | Formulating the query > Data structures: tries, top-k, and finite state transducers | 143 | `.venv/bin/python examples/ch11-discovery-ux/trie_topk.py` |
| `examples/ch11-discovery-ux/suggestion_privacy.py` | Helping Users Formulate, Judge, and Explore (`ch11-discovery-ux`) | Formulating the query > Privacy thresholds for suggestions | 218 | `.venv/bin/python examples/ch11-discovery-ux/suggestion_privacy.py` |
| `examples/ch13-chunking-context/recursive_split.py` | Chunking and Reconstructing Context (`ch13-chunking-context`) | Chunking strategies > Recursive splitting | 170 | `.venv/bin/python examples/ch13-chunking-context/recursive_split.py` |
| `examples/ch13-chunking-context/merge_windows.py` | Chunking and Reconstructing Context (`ch13-chunking-context`) | Reconstructing context from retrieved units > Merging overlapping hits | 342 | `.venv/bin/python examples/ch13-chunking-context/merge_windows.py` |
| `examples/ch13-chunking-context/knapsack_packing.py` | Chunking and Reconstructing Context (`ch13-chunking-context`) | Packing context under a token budget > Packing as a knapsack problem | 418 | `.venv/bin/python examples/ch13-chunking-context/knapsack_packing.py` |
| `examples/ch13-chunking-context/validity_conflicts.py` | Chunking and Reconstructing Context (`ch13-chunking-context`) | Conflicting evidence and validity checks | 583 | `.venv/bin/python examples/ch13-chunking-context/validity_conflicts.py` |
| `examples/ch14-rag-agents/intent_router.py` | RAG Configurations, Multimodal Retrieval, and Agent Search (`ch14-rag-agents`) | Intent routing: deciding what to return > Implementing the router | 143 | `.venv/bin/python examples/ch14-rag-agents/intent_router.py` |
| `examples/ch14-rag-agents/agent_loop.py` | RAG Configurations, Multimodal Retrieval, and Agent Search (`ch14-rag-agents`) | Search as a tool for agents > The agent loop, budgets, and stopping rules | 346 | `.venv/bin/python examples/ch14-rag-agents/agent_loop.py` |
| `examples/ch15-retrieval-experiments/paired_tests.py` | Retrieval and Ranking Experiments (`ch15-retrieval-experiments`) | Statistical significance and power > Paired tests on per-query differences | 433 | `.venv/bin/python examples/ch15-retrieval-experiments/paired_tests.py` |
| `examples/ch16-answer-quality-judges/deterministic_validation.py` | Answer Quality and Human Versus AI Judges (`ch16-answer-quality-judges`) | Deterministic validation first | 83 | `.venv/bin/python examples/ch16-answer-quality-judges/deterministic_validation.py` |
| `examples/ch17-feedback/off_policy_estimates.py` | Feedback, Exposure, and Optimization (`ch17-feedback`) | Counterfactual evaluation and learning > Worked example: IPS, clipping, SNIPS, effective sample size, doubly robust | 450 | `.venv/bin/python examples/ch17-feedback/off_policy_estimates.py` |
| `examples/ch17-feedback/team_draft_interleaving.py` | Feedback, Exposure, and Optimization (`ch17-feedback`) | Interleaving for comparing rankers > Team-draft interleaving | 524 | `.venv/bin/python examples/ch17-feedback/team_draft_interleaving.py` |

## Skipped listings

None. All 50 listings have a script. Some run in a reduced or substituted form:

| Script | What differs from the book |
|---|---|
| `appendix-e-ann-faiss/*.py` | The book's data (10 million 768-dimensional embeddings) is not shipped. The scripts use 20,000 seeded synthetic unit vectors with d = 128: `IVF64,PQ16,RFlat` instead of `IVF4096,PQ96,RFlat`, and nprobe up to 64. The book's `assert faiss.__version__ == "1.15.1"` is replaced by printing the installed version. Without faiss-cpu, each script prints a skip message and exits 0. The book states no numeric outputs for these listings. |
| `appendix-e-ann-faiss/gpu_flat_scan.py`, `ivfpq_gpu_rerank.py` | Need a CUDA build of Faiss and a GPU. Without one, they run the same search on the CPU (and the book's host-side rerank). |
| `appendix-c-postings-facets/leapfrog_conjunction.py` | The scaled segment uses Python's `random.Random(17)`. The book's draw came from a generator that is not available, so its counts are printed for comparison and not asserted (see DISCREPANCIES.md). |
| `ch07-ranking-features/lambdamart_lightgbm.py` | Needs `lightgbm`, which is not a dependency of the package. Without it the script prints `SKIP` and exits 0. With lightgbm 4.7 it trains on synthetic data (validation NDCG@10 of about 0.93). |
| `ch07-ranking-features/point_in_time_join.py` | Uses the book's pandas function when pandas is installed. Otherwise a pure-Python as-of join with the same behaviour runs. Both give the book's table. |
| `ch07-ranking-features/gbdt_codegen_missing.py` | Wraps the book's abridged excerpt from the framework's code generator unchanged; the `...` runs as a no-op. |
| `ch08b-confidential/reconstruct_postings.py` | Configuration B stems with Porter step 1c only, since there is no stemmer dependency. It is the only Porter rule that changes a token of this sentence. |
| `ch13-chunking-context/validity_conflicts.py` | The corpus has no pair of current approved bulletins that contradict each other, so the script adds one inline (`SB-901@A` / `SB-902@A`, illustrative). |
| `ch14-rag-agents/intent_router.py`, `agent_loop.py` | No model calls. The router's classifier is a deterministic keyword stand-in. The agent's planner is scripted, and its search tool is a term-overlap search over `corpus/a17` with the ACL check inside it. |
| `ch15-retrieval-experiments/paired_tests.py` | scipy is not a dependency. The script uses the book's critical value (2.201 for 11 degrees of freedom) instead of computing it from the t distribution. |
