"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: Exact top-k: the reference answer
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 86

Computes the exact top 10 with IndexFlatIP and saves the ground-truth ids (to a
temporary directory). Prints the top 10 of query 0 and checks it against a numpy scan.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: no index parameters to scale. The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/exact_topk.py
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
    import os
    import tempfile
    os.chdir(tempfile.mkdtemp(prefix="sdabook-faiss-"))   # np.save below writes here
    # assert faiss.__version__ == "1.15.1"   (book pin; see docstring)

    # xb, xq: synthetic stand-ins built above (book: np.load of the a17 e5 embedding files)

    flat = faiss.IndexFlatIP(d)          # exact inner product, full float32 vectors
    flat.add(xb)                         # copies 4·N·d bytes into the index: 30.72 GB at N = 10M
    D_gt, I_gt = flat.search(xq, k)      # D: scores, I: row ids, both (nq, k)
    np.save("gt_ids_k10.npy", I_gt)
    print("query 0 exact top 10:", I_gt[0].tolist())
    print("scores:", " ".join(f"{x:.4f}" for x in D_gt[0]))
    s = xb @ xq[0]
    ref = np.argsort(-s, kind="stable")[:k]
    assert np.allclose(np.sort(s[ref])[::-1], D_gt[0], atol=1e-5)
    print("ground truth saved to", os.path.abspath("gt_ids_k10.npy"))


if __name__ == "__main__":
    main()
