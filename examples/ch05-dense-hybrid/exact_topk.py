"""Chapter 5, Dense, Learned Sparse, and Hybrid Retrieval.
Section: One query, two coordinate systems > Exact top-k first.
Source: book/chapters/ch05-dense-hybrid.adoc, listing at line 286.

Runs the book's batched exact top-k (argpartition, then sort only k items) on seeded
random unit vectors (N = 20,000, d = 768, 8 queries), checks it against a full sort,
and prints the chapter's cost arithmetic for N = 10,000,000 at d = 768 in float32
(book: 30.72 GB, 15.36 GFLOP per query, about 1.5 s at 20 GB/s). Vectors are synthetic.

Run: .venv/bin/python examples/ch05-dense-hybrid/exact_topk.py
"""
import time

import numpy as np

def exact_topk(Q, X, k):
    """Q: (nq, d) unit queries; X: (N, d) unit documents. Returns ids and scores."""
    S = Q @ X.T                                   # (nq, N) dot products = cosine
    idx = np.argpartition(-S, k, axis=1)[:, :k]   # O(N) selection, unordered
    part = np.take_along_axis(S, idx, axis=1)
    order = np.argsort(-part, axis=1)             # sort only k items
    return np.take_along_axis(idx, order, axis=1), np.take_along_axis(part, order, axis=1)


def unit(a):
    return a / np.linalg.norm(a, axis=1, keepdims=True)


def main():
    rng = np.random.default_rng(1729)
    N, d, nq, k = 20_000, 768, 8, 10
    X = unit(rng.standard_normal((N, d)).astype(np.float32))
    Q = unit(X[:nq] + 0.5 * unit(rng.standard_normal((nq, d)).astype(np.float32)))
    t = time.perf_counter()
    ids, scores = exact_topk(Q, X, k)
    ms = (time.perf_counter() - t) * 1000
    full = np.argsort(-(Q @ X.T), axis=1)[:, :k]
    assert np.array_equal(ids, full)
    print(f"N={N:,} d={d} queries={nq} k={k}: {ms:.1f} ms, identical to a full sort")
    print("query 0 top 5:", [(int(i), round(float(s), 3)) for i, s in zip(ids[0, :5], scores[0, :5])])

    N, d = 10_000_000, 768
    gb = N * d * 4 / 1e9
    gflop = 2 * N * d / 1e9
    print(f"N=10,000,000 d=768 float32: memory {gb:.2f} GB, compute {gflop:.2f} GFLOP/query, "
          f"traffic at 20 GB/s {gb / 20:.2f} s")
    assert round(gb, 2) == 30.72 and round(gflop, 2) == 15.36


if __name__ == "__main__":
    main()
