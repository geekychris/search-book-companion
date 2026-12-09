"""Appendix C: Postings, Scoring, Facets, and the Storage Path
Section: Iterator mechanics > A rare part number against a common term
Source: book/chapters/appendix-c-postings-facets.adoc, listing at line 265

Runs the book's `leapfrog` conjunction twice:

1. On the eight-record miniature A17 corpus, `a17-004 AND valve` -> {1, 3} after two
   advances on `valve` (asserted).
2. On a scaled segment of 1,000,000 documents (`valve` in 120,000, a part number in 40,
   uniform doc IDs, seed 17), with an iterator that counts the 256-doc blocks it decodes.
   The book's numbers come from its own figure script (`appE_common.scaled_case`), whose
   random draw this script does not reproduce, so they are printed for comparison only;
   the occupancy-formula expectation (about 38.4 blocks) is the meaningful check.

All records are illustrative.
Run: .venv/bin/python examples/appendix-c-postings-facets/leapfrog_conjunction.py
"""
import bisect
import random


def leapfrog(lead, other):
    """Conjunction of two DocIdSetIterator-like objects: lead is the cheaper one."""
    out = []
    doc = lead.nextDoc()
    while doc is not None:
        o = other.advance(doc)          # skips blocks whose last doc < doc
        if o is None:
            break
        if o == doc:
            out.append(doc)
            doc = lead.nextDoc()
        else:
            doc = lead.advance(o)       # the other iterator overshot: catch the lead up
    return out


# --- scaffolding: a DocIdSetIterator over a sorted list, with 256-doc blocks --------------
class ListIterator:
    BLOCK = 256

    def __init__(self, docs):
        self.docs, self.i = docs, -1
        self.advances = 0
        self.decoded = set()            # block numbers whose doc IDs were decoded

    def _at(self, i):
        if i >= len(self.docs):
            self.i = len(self.docs)
            return None                 # NO_MORE_DOCS
        self.i = i
        self.decoded.add(i // self.BLOCK)
        return self.docs[i]

    def nextDoc(self):
        return self._at(self.i + 1)

    def advance(self, target):
        self.advances += 1
        return self._at(bisect.bisect_left(self.docs, target, self.i + 1))


def main():
    # Miniature corpus postings (appendix C, "A miniature A17 corpus").
    a17_004 = ListIterator([1, 3])
    valve = ListIterator([0, 1, 2, 3, 4, 6, 7])
    result = leapfrog(a17_004, valve)
    print(f"a17-004 AND valve -> {set(result)} after {valve.advances} advances on valve")
    assert result == [1, 3] and valve.advances == 2

    # Scaled segment.
    rnd = random.Random(17)
    n_docs = 1_000_000
    valve_docs = sorted(rnd.sample(range(n_docs), 120_000))
    part_docs = sorted(rnd.sample(range(n_docs), 40))
    lead, other = ListIterator(part_docs), ListIterator(valve_docs)
    hits = leapfrog(lead, other)
    n_blocks = -(-len(valve_docs) // 256)
    expected = n_blocks * (1 - (1 - 1 / n_blocks) ** 40)
    print(f"scaled: valve has {n_blocks} blocks; leapfrog decoded {len(other.decoded)} "
          f"(occupancy expectation {expected:.1f}); advance calls {lead.advances + other.advances}; "
          f"matches {len(hits)}")
    print("book (its own seed-17 draw): 39 blocks decoded, 74 advance calls, 6 matches")
    assert n_blocks == 469 and abs(expected - 38.4) < 0.05
    assert len(other.decoded) <= 40


if __name__ == "__main__":
    main()
