"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: IVF with product quantization > Building the index
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 226

Builds the IVF-PQ index with an exact-rerank wrapper and prints the inverted lists'
imbalance factor (1.0 means perfectly balanced).

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: "IVF4096,PQ96,RFlat" -> "IVF64,PQ16,RFlat" (still 8 dimensions per PQ subvector), and
4096 * 64 training vectors -> 64 * 160 = 10,240 (PQ wants at least 39 * 256). The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/ivfpq_build.py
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


def main():
    index = faiss.index_factory(d, "IVF64,PQ16,RFlat", faiss.METRIC_INNER_PRODUCT)   # book: "IVF4096,PQ96,RFlat"

    rng = np.random.default_rng(17)
    xt = xb[np.sort(rng.choice(xb.shape[0], 64 * 160, replace=False))]   # book: 4096 * 64
    index.train(xt)          # spherical k-means for 4,096 centroids, then 96 PQ codebooks on residuals
    index.add(xb)            # assign, encode; RFlat also keeps a full float32 copy for reranking

    ivf = faiss.extract_index_ivf(index)                 # the IndexIVFPQ inside the refine wrapper
    print(ivf.invlists.imbalance_factor())               # 1.0 means perfectly balanced lists
    sizes = [ivf.invlists.list_size(i) for i in range(ivf.nlist)]
    print(f"nlist={ivf.nlist}, M={faiss.downcast_index(index.base_index).pq.M}, list sizes min/mean/max = "
          f"{min(sizes)}/{np.mean(sizes):.0f}/{max(sizes)}, ntotal={index.ntotal}")
    assert index.ntotal == xb.shape[0]


if __name__ == "__main__":
    main()
