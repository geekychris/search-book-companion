"""Appendix D: Distributed Search and Merging Sorted Streams
Section: Top-k hits versus exact facet totals > Exact merge by bucket key
Source: book/chapters/appendix-d-stream-merge.adoc, listing at line 519

The supplier-facet counterexample: three shards each send only their local top 2, and
the coordinator reports Fenmark 19, Kaltwerk 18 while the true top 2 is Velloc 24,
Fenmark 19. The book's exact merge of complete shard contributions fixes it; an
over-fetch of 3 buckets per shard also gets the right top 2. Counts are illustrative.

Run: .venv/bin/python examples/appendix-d-stream-merge/facet_merge_exact.py
"""


def merge_facet_exact(shard_counts, k):
    """shard_counts: one dict per shard, bucket key -> exact count over that shard's full match set.
    Expected O(sum of b_i) to sum with a hash map, O(B log k) to select, O(B) space."""
    total = {}
    for counts in shard_counts:
        for bucket, n in counts.items():
            total[bucket] = total.get(bucket, 0) + n
    return sorted(total.items(), key=lambda kv: (-kv[1], kv[0]))[:k]   # count desc, key asc


# --- scaffolding: exact per-shard supplier counts for `cold-soak restart` ----------------
SHARDS = [
    {"Velloc": 8, "Kaltwerk": 9, "Durasel": 1, "Nordtherm": 10},   # S1
    {"Velloc": 8, "Fenmark": 9, "Durasel": 10, "Nordtherm": 2},    # S2
    {"Velloc": 8, "Fenmark": 10, "Kaltwerk": 9, "Durasel": 2},     # S3
]


def local_top(counts, n):
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n])


def main():
    naive = merge_facet_exact([local_top(s, 2) for s in SHARDS], k=2)
    exact = merge_facet_exact(SHARDS, k=2)
    over = merge_facet_exact([local_top(s, 3) for s in SHARDS], k=2)
    print("local top 2 summed:", naive)
    print("exact merge:       ", exact)
    print("over-fetch 3:      ", over)
    assert naive == [("Fenmark", 19), ("Kaltwerk", 18)]
    assert exact == [("Velloc", 24), ("Fenmark", 19)]
    assert over == exact


if __name__ == "__main__":
    main()
