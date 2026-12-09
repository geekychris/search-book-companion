"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: Neighbour graphs > HNSW in Faiss
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 403

Builds HNSW32 with efConstruction = 200, searches with efSearch = 64 and prints the
mean distance evaluations and edges traversed per query (hnsw_stats), plus recall@10.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: HNSW parameters unchanged (M_h = 32, efConstruction = 200, efSearch = 64). The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/hnsw_search.py
"""
import sys

import numpy as np

try:
    import faiss
except ImportError:
    print("faiss is not installed; skipping (install with: uv pip install -e '.[faiss]')")
    sys.exit(0)


# --- scaffolding: synthetic stand-in for the A17 chunk and query embeddings --------------
def make_vectors(n, d, seed, n_clusters=64, spread=0.35):
    rng = np.random.default_rng(seed)
    centers = np.random.default_rng(17).normal(size=(n_clusters, d))
    x = centers[rng.integers(0, n_clusters, n)] + spread * rng.normal(size=(n, d))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    return np.ascontiguousarray(x, dtype=np.float32)


d, k = 128, 10
xb = make_vectors(20_000, d, seed=1)          # (N, d) float32, unit rows
xq = make_vectors(50, d, seed=2)              # row 0 stands in for the check-valve query
print(f"faiss {faiss.__version__} (book pins 1.15.1); N={xb.shape[0]}, d={d}, nq={xq.shape[0]}")

def build_ivfpq(xb):
    """The listing at line 226, scaled: IVF4096,PQ96,RFlat -> IVF64,PQ16,RFlat."""
    index = faiss.index_factory(d, "IVF64,PQ16,RFlat", faiss.METRIC_INNER_PRODUCT)
    rng = np.random.default_rng(17)
    xt = xb[np.sort(rng.choice(xb.shape[0], 64 * 160, replace=False))]
    index.train(xt)
    index.add(xb)
    return index


def exact_gt(xb, xq, k):
    flat = faiss.IndexFlatIP(d)
    flat.add(xb)
    return flat.search(xq, k)


def main():
    hnsw = faiss.IndexHNSWFlat(d, 32, faiss.METRIC_INNER_PRODUCT)   # M_h = 32; the factory string is "HNSW32"
    hnsw.hnsw.efConstruction = 200                                  # default 40
    hnsw.add(xb)                                                    # builds the graph; uses all OpenMP threads

    faiss.cvar.hnsw_stats.reset()
    D, I = hnsw.search(xq, k, params=faiss.SearchParametersHNSW(efSearch=64))   # default efSearch is 16
    st = faiss.cvar.hnsw_stats
    print(st.ndis / len(xq), st.nhops / len(xq))     # distance evaluations and edges traversed per query
    _, I_gt = exact_gt(xb, xq, k)
    recall = np.mean([len(set(a) & set(b)) / k for a, b in zip(I, I_gt)])
    print(f"recall@10 over {len(xq)} queries: {recall:.3f}")
    assert st.ndis > 0


if __name__ == "__main__":
    main()
