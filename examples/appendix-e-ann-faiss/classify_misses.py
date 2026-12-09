"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: IVF with product quantization > Two ways to lose a true neighbour
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 316

Classifies every exact top-10 neighbour as found, unprobed (miss 1: its list was not
probed) or dropped (miss 2: probed but squeezed out of the k' approximate candidates),
for a few (nprobe, k_factor) settings. Checks that the three counts add up to nq * k.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: "IVF4096,PQ96,RFlat" -> "IVF64,PQ16,RFlat"; nprobe values scaled to 64 lists. The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/classify_misses.py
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


from collections import Counter

def classify_misses(index, xq, xb, I_gt, k, nprobe, k_factor):
    """For each exact top-k neighbour: 'found', 'unprobed' (miss 1) or 'dropped' (miss 2)."""
    ivf = faiss.extract_index_ivf(index)
    base = faiss.downcast_index(index.base_index)                 # the IndexIVFPQ, unreranked
    _, probed = ivf.quantizer.search(xq, nprobe)                  # lists each query opens
    _, kept = base.search(xq, k * k_factor, params=faiss.SearchParametersIVF(nprobe=nprobe))
    out = Counter()
    for qi in range(len(xq)):
        gt = I_gt[qi, :k]
        _, home = ivf.quantizer.search(np.ascontiguousarray(xb[gt]), 1)   # each neighbour's list
        for t, lst in zip(gt, home[:, 0]):
            if lst not in probed[qi]:
                out["unprobed"] += 1
            elif t not in kept[qi]:
                out["dropped"] += 1
            else:
                out["found"] += 1
    return out


def main():
    index = build_ivfpq(xb)
    _, I_gt = exact_gt(xb, xq, k)
    for nprobe, k_factor in [(1, 1), (2, 1), (4, 2), (16, 20)]:
        out = classify_misses(index, xq, xb, I_gt, k, nprobe, k_factor)
        print(f"nprobe={nprobe:>2} k_factor={k_factor:>2}: found {out['found']:>3}, "
              f"unprobed {out['unprobed']:>3}, dropped {out['dropped']:>3}")
        assert sum(out.values()) == len(xq) * k


if __name__ == "__main__":
    main()
