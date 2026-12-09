"""Put the measured throughput next to the numbers chapter 7 quotes.

Usage: python summary.py RESULTS_DIR

Reads the RESULT lines in RESULTS_DIR/*.log. Two models are measured:
  committed  the upstream's pre-generated examples/generated (the model behind the
             README table that ch07 reproduces); upstream bench = its own drivers
             on uniform random features
  trained    the model this runner trains with the upstream's documented command
             (same 500 trees / depth 6 settings), on realistic features with NaNs
"""
import glob
import os
import re
import sys

PAT = re.compile(r"RESULT backend=(\S+) model=(\S+) op=(\S+) n=(\d+) k=(\d+) ms=([\d.]+) mitems_s=([\d.]+)")

# (label, book value in ms, book source)
BOOK = {
    ("cpu-1", 100_000): (15, "ch07 table / README"),
    ("cpu-1", 1_000_000): (154, "ch07 table / README"),
    ("cpu-1", 5_000_000): (765, "ch07 table / README"),
    ("metal", 100_000): (0.47, "ch07 table / README"),
    ("metal", 1_000_000): (2.9, "ch07 table / README"),
    ("metal", 5_000_000): (13, "ch07 table / README"),
    ("cpu-topk", 1_000_000): (228, "ch07 table (score + qsort)"),
    ("cpu-topk", 5_000_000): (1186, "ch07 table (score + qsort)"),
    ("metal-topk", 1_000_000): (53, "ch07 table (fused top-100)"),
    ("metal-topk", 5_000_000): (47, "ch07 table (fused top-100)"),
}


def main():
    res = sys.argv[1]
    m = {}
    threads = None
    for log in glob.glob(os.path.join(res, "*.log")):
        for line in open(log):
            r = PAT.search(line)
            if r:
                b, model, op, n, k, ms, mi = r.groups()
                m[(b, model, op, int(n))] = float(ms)
                if b.startswith("cpu-") and b.endswith("threads"):
                    threads = b
    sizes = sorted({k[3] for k in m})

    def cell(b, model, op, n):
        ms = m.get((b, model, op, n))
        return f"{ms:9.2f} ms {n / ms / 1000:7.1f}M/s" if ms else f"{'-':>21}"

    def book(key, n):
        v = BOOK.get((key, n))
        return f"{v[0]:9.2f} ms {n / v[0] / 1000:7.1f}M/s" if v else f"{'-':>21}"

    print("\n=== Chapter 7 claims vs this run (ms per request, M items/s) ===")
    print("committed = upstream's pre-generated model (README/book numbers); trained = fresh model from the documented pipeline")
    hdr = f"{'measurement':<44} {'N':>9}  {'book (repo README)':>21}  {'committed, upstream bench':>25}  {'committed, harness':>21}  {'trained, harness':>21}"
    print(hdr)
    print("-" * len(hdr))
    rows = [
        ("CPU, 1 thread, score all", "cpu-1", "cpu-1thread", "upstream-bench-score", "score"),
        (f"CPU, {threads or 'N threads'}, score all", None, threads, None, "score"),
        ("CPU top-100 (1 thread score+qsort | N-thread heap)", "cpu-topk", None, None, None),
        ("Metal, score all (scores back to host)", "metal", "metal", "upstream-bench-score", "score"),
        ("Metal, fused device top-100", "metal-topk", "metal", "upstream-bench-fused-topk", "fused-device-topk"),
        ("Metal, score all + host heap top-100", None, "metal", None, "score+host-heap-topk"),
        ("CUDA, score all", None, "cuda", "upstream-bench-score", "score"),
        ("CUDA, fused device top-100", None, "cuda", "upstream-bench-fused-topk", "fused-device-topk"),
    ]
    for label, bkey, b, up_op, h_op in rows:
        for n in sizes:
            if bkey == "cpu-topk":
                up = cell("cpu-1thread", "committed", "upstream-bench-score+qsort", n)
                hc = cell(threads, "committed", "score+heap-topk", n) if threads else f"{'-':>21}"
                ht = cell(threads, "trained", "score+heap-topk", n) if threads else f"{'-':>21}"
            else:
                if b is None:
                    continue
                up = cell(b, "committed", up_op, n) if up_op else f"{'-':>21}"
                hc = cell(b, "committed", h_op, n)
                ht = cell(b, "trained", h_op, n)
            if up.strip() == hc.strip() == ht.strip() == "-":
                continue
            print(f"{label:<44} {n:>9,}  {book(bkey, n) if bkey else f'{chr(45):>21}'}  {up:>25}  {hc}  {ht}")
    if not any(k[0] == "cuda" for k in m):
        print("\nCUDA: not run on this machine (book/README quote 50-300M items/s on unnamed NVIDIA hardware).")


if __name__ == "__main__":
    main()
