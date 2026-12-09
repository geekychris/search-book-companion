"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: IVF with product quantization > Following the query
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 274

Searches the refined IVF-PQ index with nprobe = 16 and k_factor = 20 (the base index
returns k' = 200 candidates, reranked exactly) and compares the result with the exact
top 10.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: "IVF4096,PQ96,RFlat" -> "IVF64,PQ16,RFlat". The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/ivfpq_search_refine.py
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
    index = build_ivfpq(xb)
    params = faiss.IndexRefineSearchParameters(
        k_factor=20,                                             # base index returns k' = 200
        base_index_params=faiss.SearchParametersIVF(nprobe=16),
    )
    D, I = index.search(xq[:1], k, params=params)
    _, I_gt = exact_gt(xb, xq[:1], k)
    print("approximate top 10:", I[0].tolist())
    print("exact top 10:      ", I_gt[0].tolist())
    print(f"recall@10 for query 0: {len(set(I[0]) & set(I_gt[0])) / k:.1f}")


if __name__ == "__main__":
    main()
