"""Appendix E: Embedding Search, Faiss, and Approximate Nearest Neighbors
Section: IVF with product quantization > IVF-PQ on the GPU
Source: book/chapters/appendix-e-ann-faiss.adoc, listing at line 356

Clones the trained IVF-PQ base index to GPU 0, searches k * 20 candidates and reranks
them exactly on the host. Without a CUDA build of Faiss or a GPU it prints a skip
message and runs the same candidate search on the CPU base index, then the book's
host-side `rerank`, and reports recall@10 against the exact answer.

Scaled down: the book's experiment uses N = 10,000,000 chunk embeddings of d = 768 from
a fine-tuned e5 model (files a17_chunks_*.npy and a17_queries_*.npy, not shipped). This
script uses N = 20,000 synthetic unit vectors of d = 128 drawn from a seeded Gaussian
mixture, and scales the index to match: "IVF4096,PQ96,RFlat" -> "IVF64,PQ16,RFlat"; the GPU float16 lookup-table note does not apply at M = 16. The vectors, records and scores are
illustrative; the book states no outputs for this listing beyond its comments.
The book pins Faiss 1.15.1; the installed version is printed instead of asserted.
Requires faiss-cpu (pip install -e '.[faiss]'); without it the script skips politely.

Run: .venv/bin/python examples/appendix-e-ann-faiss/ivfpq_gpu_rerank.py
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
    _, I_gt = exact_gt(xb, xq, k)
    gpu = hasattr(faiss, "GpuClonerOptions") and faiss.get_num_gpus() > 0
    if gpu:
        res = faiss.StandardGpuResources()
        cpu_ivfpq = faiss.downcast_index(index.base_index)   # the trained, populated IndexIVFPQ
        co = faiss.GpuClonerOptions()
        co.useFloat16 = True        # becomes useFloat16LookupTables for IVF-PQ; required for 96 sub-quantizers
        co.use_cuvs = False         # the 1.15.1 default; True dispatches to cuVS where supported
        gpu_ivfpq = faiss.index_cpu_to_gpu(res, 0, cpu_ivfpq, co)

        Dc, Ic = gpu_ivfpq.search(xq, k * 20, params=faiss.SearchParametersIVF(nprobe=16))
    else:
        print("no GPU support in this Faiss build (or no GPU); skipping the GPU clone and")
        print("running the candidate search on the CPU IndexIVFPQ instead")
        cpu_ivfpq = faiss.downcast_index(index.base_index)
        Dc, Ic = cpu_ivfpq.search(xq, k * 20, params=faiss.SearchParametersIVF(nprobe=16))

    # Rerank on the host: the 1.15.1 GPU cloner does not convert IndexRefine wrappers.
    def rerank(xq, xb, Ic, k):
        out = []
        for q, cand in zip(xq, Ic):
            cand = cand[cand >= 0]
            s = np.asarray(xb[np.sort(cand)]) @ q          # sorted ids give friendlier reads from a memmap
            out.append(np.sort(cand)[np.argsort(-s)[:k]])
        return np.array(out)

    I = rerank(xq, xb, Ic, k)
    recall = np.mean([len(set(a) & set(b)) / k for a, b in zip(I, I_gt)])
    print(f"query 0 reranked top 10: {I[0].tolist()}")
    print(f"recall@10 over {len(xq)} queries: {recall:.3f}")


if __name__ == "__main__":
    main()
