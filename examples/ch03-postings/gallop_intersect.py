"""Chapter 3, Positional Postings and Structured Evidence.
Section: The dictionary and the posting list > Boolean retrieval over postings > AND: intersection.
Source: book/chapters/ch03-postings.adoc, listing at line 189.

Builds the positional postings for the chapter's five illustrative A17 records,
prints the selected postings the book shows, answers ``heater AND a17-004`` (book:
{1}) and runs the galloping trace from the text: S = [3, 9, 41, 1024, 5000] against
the 2,001 multiples of 3 from 0 to 6,000. The book states the intersection is {3, 9},
"roughly 60 comparisons instead of 2,006", and the figure caption says 57 comparisons.
Comparisons are counted as the ``arr[i] < target`` tests inside ``gallop()``.

Run: .venv/bin/python examples/ch03-postings/gallop_intersect.py
"""
import re
from collections import defaultdict


def gallop(arr, lo, target):
    """Return the first index >= lo with arr[index] >= target."""
    step = 1
    hi = lo
    while hi < len(arr) and arr[hi] < target:
        lo = hi + 1
        hi += step
        step *= 2
    hi = min(hi, len(arr))
    while lo < hi:                      # binary search in [lo, hi)
        mid = (lo + hi) // 2
        if arr[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo

def intersect(lists):
    """Leapfrog intersection of sorted doc-ID lists, shortest first."""
    lists = sorted(lists, key=len)
    idx = [0] * len(lists)
    out = []
    while idx[0] < len(lists[0]):
        target = lists[0][idx[0]]
        agreed = True
        for k in range(1, len(lists)):
            idx[k] = gallop(lists[k], idx[k], target)
            if idx[k] == len(lists[k]):
                return out
            if lists[k][idx[k]] != target:
                # the other list jumped past target: re-seek the short list
                idx[0] = gallop(lists[0], idx[0], lists[k][idx[k]])
                agreed = False
                break
        if agreed:
            out.append(target)
            idx[0] += 1
    return out


# ---------------------------------------------------------------- scaffolding
DOCS = [
    "Cold-soak restart failed on assembly A17 after the seal cracked",
    "Restart after cold soak succeeded once the heater on A17-004 was replaced",
    "SB-113 rev C replaces the A17-004 seal; price $84.50 per unit",
    "We met in London on December 25th to review the A17 cold-soak failures",
    "The heater kit costs $120 and ships from Stuttgart in January",
]


def analyze(text):
    """Lowercase, split hyphenated words, keep identifiers with a digit whole, keep stop words."""
    out = []
    for raw in re.findall(r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*", text):
        if "-" in raw and any(c.isdigit() for c in raw) or "." in raw:
            out.append(raw.lower())
        else:
            out.extend(p.lower() for p in raw.split("-"))
    return out


def postings(docs):
    index = defaultdict(list)
    for d, text in enumerate(docs):
        pos = defaultdict(list)
        for p, t in enumerate(analyze(text)):
            pos[t].append(p)
        for t, pl in pos.items():
            index[t].append((d, pl))
    return index


class Counted(int):
    """An int whose ``<`` comparisons are counted."""
    count = 0

    def __lt__(self, other):
        Counted.count += 1
        return int(self) < int(other)


BOOK_POSTINGS = {
    "a17": "0:[6]  3:[10]", "a17-004": "1:[9]  2:[5]", "cold": "0:[0]  1:[2]  3:[11]",
    "heater": "1:[7]  4:[1]", "restart": "0:[2]  1:[0]", "seal": "0:[9]  2:[6]",
    "soak": "0:[1]  1:[3]  3:[12]", "the": "0:[8]  1:[6]  2:[4]  3:[9]  4:[0]",
}


def main():
    index = postings(DOCS)
    print("Selected postings, doc:[positions]")
    for term, book in BOOK_POSTINGS.items():
        got = "  ".join(f"{d}:[{','.join(map(str, pl))}]" for d, pl in index[term])
        print(f"  {term:<8} -> {got}")
        assert got == book, (term, got, book)

    docs = lambda t: [d for d, _ in index[t]]
    res = intersect([docs("heater"), docs("a17-004")])
    print(f"heater AND a17-004 -> {res}")
    assert res == [1]

    S = [Counted(x) for x in [3, 9, 41, 1024, 5000]]
    L = [Counted(x) for x in range(0, 6001, 3)]
    Counted.count = 0
    res = intersect([S, L])
    print(f"S AND L -> {[int(x) for x in res]}  (len S = {len(S)}, len L = {len(L)})")
    assert res == [3, 9]
    print(f"comparisons in gallop(): {Counted.count} (book: 'roughly 60'; figure caption: 57); "
          f"a linear merge would touch up to {len(S) + len(L):,} postings")
    assert Counted.count == 57


if __name__ == "__main__":
    main()
