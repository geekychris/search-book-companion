"""Chapter 7, Ranking at Scale and the Feature Lifecycle.
Section: The path of a query through ranking > Fusing retrieval channels >
A worked example: min-max, z-score and RRF.
Source: book/chapters/ch07-ranking-features.adoc, listing at line 146.

Fuses the book's five candidates for "approved cold-soak fix for A17" with min-max
blends (0.5/0.5 and 0.3/0.7), a z-score sum and RRF (k = 60 and k = 1), and checks
every number the text states. Scores are illustrative. The z-score helper is
scaffolding (the text describes it; the listing passes it in as ``norm``).

Run: .venv/bin/python examples/ch07-ranking-features/fusion.py
"""
import math

def min_max(scores):
    lo, hi = min(scores.values()), max(scores.values())
    if hi == lo:                      # versioned behaviour for a degenerate window
        return {d: 0.5 for d in scores}
    return {d: (s - lo) / (hi - lo) for d, s in scores.items()}

def blend(lists, weights, norm=min_max):
    out = {}
    for name, scores in lists.items():
        for d, s in norm(scores).items():
            out[d] = out.get(d, 0.0) + weights[name] * s   # missing doc contributes 0
    return sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))

def rrf(ranked_lists, k=60):
    out = {}
    for ranking in ranked_lists:
        for rank, d in enumerate(ranking, start=1):
            out[d] = out.get(d, 0.0) + 1.0 / (k + rank)
    return sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))  # deterministic ties


# ---------------------------------------------------------------- scaffolding
def z_score(scores):
    """Population standard deviation, as in the book's worked numbers."""
    mu = sum(scores.values()) / len(scores)
    sd = math.sqrt(sum((s - mu) ** 2 for s in scores.values()) / len(scores))
    return {d: (s - mu) / sd for d, s in scores.items()}


BM25 = {"rev B": 14.2, "IR-2041": 11.8, "MAN-A17": 9.1, "rev C": 8.7, "SN-077": 3.0}
COS = {"rev B": 0.80, "IR-2041": 0.71, "MAN-A17": 0.55, "rev C": 0.82, "SN-077": 0.69}
LISTS = {"bm25": BM25, "dense": COS}
ranked = lambda s: [d for d, _ in sorted(s.items(), key=lambda kv: -kv[1])]

MISMATCHES = []


def check(label, got, book, places=3):
    ok = round(got, places) == round(book, places)
    print(f"  {label:<28} {got:.{places}f}   book {book:.{places}f}{'' if ok else '   <-- differs'}")
    if not ok:
        MISMATCHES.append((label, book, round(got, places)))


def main():
    print("min-max, weights 0.5/0.5")
    r = dict(blend(LISTS, {"bm25": 0.5, "dense": 0.5}))
    for d, b in {"rev B": 0.963, "rev C": 0.754, "IR-2041": 0.689, "MAN-A17": 0.272, "SN-077": 0.259}.items():
        check(d, r[d], b)
    print("min-max, weights 0.3/0.7")
    r = dict(blend(LISTS, {"bm25": 0.3, "dense": 0.7}))
    for d, b in {"rev B": 0.948, "rev C": 0.853, "IR-2041": 0.651}.items():
        check(d, r[d], b)
    print("deeper window: sixth BM25 candidate at 1.0")
    check("rev C normalized BM25", min_max({**BM25, "extra": 1.0})["rev C"], 0.583)

    print("z-score sum")
    zb, zc = z_score(BM25), z_score(COS)
    for d, b in {"rev B": 1.290, "IR-2041": 0.651, "MAN-A17": -0.069, "rev C": -0.176, "SN-077": -1.696}.items():
        check(f"BM25 z {d}", zb[d], b)
    for d, b in {"rev C": 1.104, "rev B": 0.895, "IR-2041": -0.042, "SN-077": -0.250, "MAN-A17": -1.708}.items():
        check(f"cosine z {d}", zc[d], b)
    r = dict(blend(LISTS, {"bm25": 1, "dense": 1}, norm=z_score))
    for d, b in {"rev B": 2.186, "rev C": 0.928, "IR-2041": 0.609, "MAN-A17": -1.777, "SN-077": -1.946}.items():
        check(f"sum {d}", r[d], b)

    print("RRF, k = 60")
    fused = rrf([ranked(BM25), ranked(COS)])
    for d, b in {"rev B": 0.032522, "rev C": 0.032018, "IR-2041": 0.032002,
                 "MAN-A17": 0.031258, "SN-077": 0.031010}.items():
        check(d, dict(fused)[d], b, places=6)
    print("  order:", [d for d, _ in fused])
    assert fused[0][0] == "rev B"
    print("RRF, k = 1")
    fused1 = dict(rrf([ranked(BM25), ranked(COS)], k=1))
    for d, b in {"rev B": 0.833, "rev C": 0.700, "IR-2041": 0.583}.items():
        check(d, fused1[d], b)

    print(f"{len(MISMATCHES)} value(s) differ from the book" if MISMATCHES else "all book values reproduced")
    for m in MISMATCHES:
        print("  ", m)
    assert not MISMATCHES


if __name__ == "__main__":
    main()
