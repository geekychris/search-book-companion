"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: Exact scan on a GPU > Residency and host-to-device transfer
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 134

Runs the exact inner-product scan on GPU 0 for a batch of 32 queries. Without a
CUDA build of Faiss or a GPU it prints a skip message and runs the same search on the
CPU (IndexFlatIP) instead.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: no index parameters to scale. The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/gpu_flat_scan.py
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
    if not hasattr(faiss, "GpuIndexFlatConfig") or faiss.get_num_gpus() == 0:
        print("no GPU support in this Faiss build (or no GPU); skipping the GPU listing")
        cpu = faiss.IndexFlatIP(d)
        cpu.add(xb)
        D, I = cpu.search(xq[:32], k)
        print("CPU equivalent, query 0 top 10:", I[0].tolist())
        return
    res = faiss.StandardGpuResources()       # streams, cuBLAS handle, scratch memory for one device
    cfg = faiss.GpuIndexFlatConfig()
    cfg.device = 0
    cfg.useFloat16 = False                   # True stores the database in float16: half the memory and bytes
    gpu_flat = faiss.GpuIndexFlatIP(res, d, cfg)
    gpu_flat.add(xb)                         # one host-to-device copy of 30.72 GB

    D, I = gpu_flat.search(xq[:32], k)       # host arrays in, host arrays out
    print("GPU query 0 top 10:", I[0].tolist())


if __name__ == "__main__":
    main()
