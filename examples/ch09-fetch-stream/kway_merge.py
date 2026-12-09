"""Chapter 9, Match, Fetch, Enrich, and Stream.
Section: Two phases: match, then fetch > Bulk retrieval: a million rows >
Globally ordered streams need a k-way merge.
Source: book/chapters/ch09-fetch-stream.adoc, listing at line 1077.

Merges the book's three shard streams (A: 3, 7, 9; B: 1, 8, 12; C: 2, 4, then a bound
"nothing below 10", then 15, which arrives late) in global key order with the book's
heap-based ``kway_merge``. Shard C's generator prints when the merge has to wait for
it, which is where the book's table shows the two stalls (before 7 and before 12).
Book output: 1, 2, 3, 4, 7, 8, 9, 12, 15. Keys are illustrative.

Run: .venv/bin/python examples/ch09-fetch-stream/kway_merge.py
"""
import heapq

END = object()

def kway_merge(shards):
    """shards: dict name -> iterator yielding ('row', key, doc), ('bound', key, None), or END.
    Emits rows in global key order. A shard's entry in the heap is either a row or a bound."""
    heap, live = [], set(shards)

    def advance(name):
        item = next(shards[name], END)
        if item is END:
            live.discard(name)
        else:
            kind, key, doc = item
            heapq.heappush(heap, (key, kind == "bound", name, doc))

    for name in list(shards):
        advance(name)                       # every shard must supply a head or bound
    while heap:
        key, is_bound, name, doc = heapq.heappop(heap)
        if is_bound:
            advance(name)                   # a bound is never emitted; wait for that shard
            continue
        yield key, name, doc                # safe: every live shard has an entry >= key
        advance(name)


# ---------------------------------------------------------------- scaffolding
def shard(name, keys):
    for k in keys:
        yield ("row", k, f"{name}-doc{k}")


def shard_c():
    yield ("row", 2, "C-doc2")
    yield ("row", 4, "C-doc4")
    print("   [stall] C has nothing buffered and is not finished; merge waits")
    yield ("bound", 10, None)                # "nothing below 10"
    print("   [stall] C's bound 10 is the minimum; 12 may not go until C answers")
    yield ("row", 15, "C-doc15")             # arrives late


def main():
    shards = {"A": shard("A", [3, 7, 9]), "B": shard("B", [1, 8, 12]), "C": shard_c()}
    out = []
    for key, name, doc in kway_merge(shards):
        print(f"emit {key:>2} from {name}")
        out.append(key)
    print("Output:", ", ".join(map(str, out)))
    assert out == [1, 2, 3, 4, 7, 8, 9, 12, 15]


if __name__ == "__main__":
    main()
