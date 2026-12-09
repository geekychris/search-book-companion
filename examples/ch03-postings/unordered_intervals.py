"""Chapter 3, Positional Postings and Structured Evidence.
Section: The dictionary and the posting list > Ordered and unordered proximity.
Source: book/chapters/ch03-postings.adoc, listing at line 339.

Minimal unordered intervals over per-term position lists (a sliding-window
minimum cover). Prints the book's example for document 1 (cold [2], soak [3],
restart [0] -> [(0, 3)]) and the worked example for document 0 (interval [0, 2],
gaps 0), both with max_gaps = 1. Records are illustrative.

Run: .venv/bin/python examples/ch03-postings/unordered_intervals.py
"""
import heapq

def unordered_intervals(pos_lists, max_gaps=None):
    """pos_lists: one sorted list of positions per term (same document).
    Yields minimal [start, end] windows containing one position per term."""
    k = len(pos_lists)
    heap = [(pl[0], i, 0) for i, pl in enumerate(pos_lists)]
    heapq.heapify(heap)
    hi = max(pl[0] for pl in pos_lists)
    while True:
        lo, term, j = heap[0]
        width = hi - lo + 1
        if max_gaps is None or width - k <= max_gaps:
            yield (lo, hi)
        if j + 1 == len(pos_lists[term]):
            return
        nxt = pos_lists[term][j + 1]
        heapq.heapreplace(heap, (nxt, term, j + 1))
        hi = max(hi, nxt)


def main():
    # doc 1: cold [2], soak [3], restart [0]
    doc1 = list(unordered_intervals([[2], [3], [0]], max_gaps=1))
    print("doc 1:", doc1)   # [(0, 3)]
    assert doc1 == [(0, 3)]
    # doc 0: cold [0], soak [1], restart [2]
    doc0 = list(unordered_intervals([[0], [1], [2]], max_gaps=1))
    print("doc 0:", doc0)   # [(0, 2)], width 3, gaps 0
    assert doc0 == [(0, 2)]
    # doc 3 has cold and soak but no restart: one more document, with restart far away
    far = list(unordered_intervals([[11], [12], [30]], max_gaps=1))
    print("cold 11, soak 12, restart 30 with max_gaps=1:", far, "(no match)")
    assert far == []


if __name__ == "__main__":
    main()
