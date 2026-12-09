"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: Accuracy and scale > Protocol
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 480

The measurement loop: for each (nprobe, k_factor) it records recall@10 against the
exact answer, single-query p50/p95 latency on one thread, and IVF distance evaluations
per query, then prints the table. Latencies are from this machine and are not results
the book reports (its results are left open).

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: "IVF4096,PQ96,RFlat" -> "IVF64,PQ16,RFlat"; nprobe swept to 64 (= nlist) instead of
256; 20 queries instead of the full load. The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/sweep_protocol.py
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
    global xq
    xq = xq[:20]
    _, I_gt = exact_gt(xb, xq, k)
    import time

    def recall_at_k(I, I_gt, k=10):
        return float(np.mean([len(set(a[:k]) & set(b[:k])) / k for a, b in zip(I, I_gt)]))

    def latency_ms(index, xq, k, params, repeats=5):
        lat = []
        for _ in range(repeats):
            for q in xq:                                     # B = 1
                t0 = time.perf_counter()
                index.search(q[None, :], k, params=params)
                lat.append((time.perf_counter() - t0) * 1e3)
        return np.percentile(lat, 50), np.percentile(lat, 95)

    faiss.omp_set_num_threads(1)
    rows = []
    for nprobe in (1, 2, 4, 8, 16, 32, 64):   # book: up to 256
        for kf in (1, 2, 5, 10, 20, 50):
            p = faiss.IndexRefineSearchParameters(
                k_factor=kf, base_index_params=faiss.SearchParametersIVF(nprobe=nprobe))
            faiss.cvar.indexIVF_stats.reset()
            _, I = index.search(xq, k, params=p)
            ndis = faiss.cvar.indexIVF_stats.ndis / len(xq)
            p50, p95 = latency_ms(index, xq, k, p)
            rows.append(("IVF64,PQ16,RFlat", nprobe, kf, recall_at_k(I, I_gt), p50, p95, ndis))   # book label: "IVF4096,PQ96,RFlat"
    print(f"{'index':<18} {'nprobe':>6} {'k_fac':>5} {'R@10':>5} {'p50 ms':>7} {'p95 ms':>7} {'ndis':>8}")
    for name, nprobe, kf, rec, p50, p95, ndis in rows:
        print(f"{name:<18} {nprobe:>6} {kf:>5} {rec:>5.2f} {p50:>7.3f} {p95:>7.3f} {ndis:>8.0f}")
    full = [r for r in rows if r[1] == 64 and r[2] == 50][0]
    assert full[3] >= 0.99   # every list probed and deep rerank: essentially exact


if __name__ == "__main__":
    main()
