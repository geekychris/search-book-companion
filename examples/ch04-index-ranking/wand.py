"""Chapter 4, Index Construction, Compression, and Lexical Ranking.
Section: A minimal inverted index > Top-k evaluation and safe skipping > WAND.
Source: book/chapters/ch04-index-ranking.adoc, listing at line 423.

Runs the book's WAND on its three-term worked example (cold, soak, restart; k = 2)
and compares it with exhaustive evaluation. The book states: exhaustive scores
1 -> 1.2, 2 -> 1.6, 4 -> 6.6, 5 -> 0.8, 7 -> 0.9, 9 -> 4.9, 12 -> 1.7, 15 -> 4.3;
top two are documents 4 (6.6) and 9 (4.9); WAND does six full evaluations instead
of eight, skipping documents 5 and 12. Contributions are illustrative.

Run: .venv/bin/python examples/ch04-index-ranking/wand.py
"""
import heapq

def wand(postings, ub, k):
    """postings: term -> sorted list of (doc, contribution). Safe top-k."""
    INF = float("inf")
    ptr = {t: 0 for t in postings}
    def cur(t):
        p = postings[t]
        return p[ptr[t]][0] if ptr[t] < len(p) else INF
    heap, theta = [], 0.0
    while True:
        terms = sorted(postings, key=cur)
        acc, pivot = 0.0, None
        for t in terms:
            if cur(t) == INF:
                break
            acc += ub[t]
            if acc > theta:
                pivot = t
                break
        if pivot is None:
            break                                   # nothing left can beat theta
        pdoc = cur(pivot)
        if cur(terms[0]) == pdoc:                   # all preceding cursors aligned
            score = sum(postings[t][ptr[t]][1] for t in postings if cur(t) == pdoc)
            if len(heap) < k:
                heapq.heappush(heap, (score, pdoc))
            elif score > heap[0][0]:
                heapq.heapreplace(heap, (score, pdoc))
            if len(heap) == k:
                theta = heap[0][0]
            for t in postings:
                if cur(t) == pdoc:
                    ptr[t] += 1
        else:                                       # advance one lagging cursor
            for t in terms:
                if cur(t) < pdoc:
                    while cur(t) < pdoc:            # a real engine uses advance()
                        ptr[t] += 1
                    break
    return sorted(heap, reverse=True)


# ---------------------------------------------------------------- scaffolding
EVALUATED = []


class Post(tuple):
    """(doc, contribution); reading the contribution ([1]) marks a full evaluation."""

    def __getitem__(self, i):
        if i == 1:
            EVALUATED.append(tuple.__getitem__(self, 0))
        return tuple.__getitem__(self, i)


RAW = {
    "cold":    [(1, 1.2), (4, 2.1), (7, 0.9), (9, 1.5), (12, 1.0)],
    "soak":    [(4, 3.4), (9, 2.0), (15, 3.0)],
    "restart": [(2, 1.6), (4, 1.1), (5, 0.8), (9, 1.4), (12, 0.7), (15, 1.3)],
}
UB = {"cold": 2.1, "soak": 3.4, "restart": 1.6}


def main():
    exhaustive = {}
    for plist in RAW.values():
        for d, c in plist:
            exhaustive[d] = round(exhaustive.get(d, 0.0) + c, 6)
    print("exhaustive:", ", ".join(f"{d} -> {s:.1f}" for d, s in sorted(exhaustive.items())))
    assert exhaustive == {1: 1.2, 2: 1.6, 4: 6.6, 5: 0.8, 7: 0.9, 9: 4.9, 12: 1.7, 15: 4.3}

    postings = {t: [Post(p) for p in pl] for t, pl in RAW.items()}
    top = wand(postings, UB, k=2)
    print("WAND top 2:", [(d, round(s, 1)) for s, d in top])
    assert [(d, round(s, 1)) for s, d in top] == [(4, 6.6), (9, 4.9)]
    evaluated = sorted(set(EVALUATED))
    skipped = sorted(set(exhaustive) - set(evaluated))
    print(f"full evaluations: {len(evaluated)} {evaluated}; skipped: {skipped} "
          "(book: six evaluations, 5 and 12 skipped)")
    assert len(evaluated) == 6 and skipped == [5, 12]


if __name__ == "__main__":
    main()
