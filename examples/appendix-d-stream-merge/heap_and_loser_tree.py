"""Appendix D: Distributed Search and Merging Sorted Streams
Section: Three selection structures, traced by hand > Reference implementations
Source: book/chapters/appendix-d-stream-merge.adoc, listing at line 219

Merges the three shard streams of the `cold-soak restart` example with the book's
heap merge and loser tree. Prints the twelve-hit merged order and the loser tree's
t[0..3] after every step, and asserts both against the book's tables. Also checks both
merges against a full sort on 300 random inputs of 1 to 20 streams, as the book says.
Scores and records are illustrative.

Run: .venv/bin/python examples/appendix-d-stream-merge/heap_and_loser_tree.py
"""
import random
import heapq

END = (1, 0.0, "")                       # sentinel key: sorts after every real hit

def key(hit):                            # hit = (score, doc_key)
    score, doc = hit
    return (0, -score, doc)              # score descending, then doc key ascending

def heap_merge(streams, k):
    """Merge s sorted streams; emit at most k hits. O(s + k log s) comparisons."""
    its = [iter(s) for s in streams]
    heap = []
    for i, it in enumerate(its):
        hit = next(it, None)
        heap.append((key(hit), i, hit) if hit else (END, i, None))
    heapq.heapify(heap)                  # O(s)
    out = []
    while len(out) < k and heap[0][0] != END:
        _, i, hit = heap[0]
        out.append(hit)
        nxt = next(its[i], None)         # blocks here if stream i is slow: the stall
        heapq.heapreplace(heap, (key(nxt), i, nxt) if nxt else (END, i, None))
    return out

class LoserTree:
    """Knuth's tree of losers. t[0] = winning stream, t[j] = loser of the match at node j."""
    def __init__(self, streams):
        self.its = [iter(s) for s in streams]
        self.L = 1 << max(1, (len(streams) - 1).bit_length())   # leaves, padded to 2^m
        self.head = [self._pull(i) for i in range(len(streams))]
        self.head += [(END, None)] * (self.L - len(streams))     # padding leaves are exhausted
        self.t = [0] * self.L
        node = [None] * self.L + list(range(self.L))             # node[L + i] = leaf i
        for j in range(self.L - 1, 0, -1):                       # L - 1 matches, bottom-up
            a, b = node[2 * j], node[2 * j + 1]
            if self.head[b][0] < self.head[a][0]:
                a, b = b, a
            node[j], self.t[j] = a, b                            # winner up, loser stays
        self.t[0] = node[1]

    def _pull(self, i):
        hit = next(self.its[i], None)
        return (key(hit), hit) if hit else (END, None)

    def pop(self):
        w = self.t[0]
        if self.head[w][0] == END:
            return None                                          # every stream is exhausted
        hit = self.head[w][1]
        self.head[w] = self._pull(w)                             # replace the winner's head
        j = (self.L + w) // 2
        while j:                                                 # replay leaf-to-root path
            if self.head[self.t[j]][0] < self.head[w][0]:
                self.t[j], w = w, self.t[j]                      # stored loser wins this match
            j //= 2
        self.t[0] = w
        return hit


# --- scaffolding -------------------------------------------------------------------------
S1 = [(9.1, "IR-2291"), (7.4, "MAN-0412"), (6.0, "IR-2310"), (3.2, "MAN-0077")]
S2 = [(8.7, "SB-113-C"), (7.4, "IR-2288"), (5.5, "SB-113-B"), (2.9, "SN-0031")]
S3 = [(9.1, "IR-2305"), (6.8, "SN-0045"), (6.0, "IR-2299"), (4.1, "MAN-0150")]

BOOK_ORDER = ["IR-2291", "IR-2305", "SB-113-C", "IR-2288", "MAN-0412", "SN-0045",
              "IR-2299", "IR-2310", "SB-113-B", "MAN-0150", "MAN-0077", "SN-0031"]
# Loser-tree trace table: t[0], t[1], t[2], t[3] after steps 0..12 (stream numbers 1..3, "pad").
BOOK_T = ["S1 S3 S2 pad", "S3 S2 S1 pad", "S2 S3 S1 pad", "S2 S3 S1 pad", "S1 S3 S2 pad",
          "S3 S1 S2 pad", "S3 S1 S2 pad", "S1 S3 S2 pad", "S2 S3 S1 pad", "S3 S1 S2 pad",
          "S1 S3 S2 pad", "S2 S3 S1 pad", "S2 S3 S1 pad"]


def t_state(tree):
    return " ".join("pad" if i >= 3 else f"S{i + 1}" for i in tree.t)


def main():
    streams = [S1, S2, S3]
    heap_out = heap_merge(streams, k=12)
    for rank, (score, doc) in enumerate(heap_out, 1):
        shard = next(f"S{n}" for n, s in enumerate(streams, 1) if (score, doc) in s)
        print(f"{rank:>2}  {score:.1f} {doc:<9} {shard}")
    assert [d for _, d in heap_out] == BOOK_ORDER

    tree = LoserTree(streams)
    states = [t_state(tree)]
    loser_out = []
    while (hit := tree.pop()) is not None:
        loser_out.append(hit)
        states.append(t_state(tree))
    print("\nloser tree t[0] t[1] t[2] t[3] after each step:")
    for step, st in enumerate(states):
        mark = "" if step >= len(BOOK_T) or st == BOOK_T[step] else f"   (book: {BOOK_T[step]})"
        print(f"  step {step:>2}: {st}{mark}")
    assert loser_out == heap_out
    assert states[:len(BOOK_T)] == BOOK_T

    rnd = random.Random(1729)
    for _ in range(300):
        ss = []
        for _ in range(rnd.randint(1, 20)):
            s = [(round(rnd.uniform(0, 10), 1), f"D{rnd.randrange(10**6):06d}")
                 for _ in range(rnd.randint(0, 8))]
            ss.append(sorted(set(s), key=key))
        all_hits = sorted({h for s in ss for h in s}, key=key)
        # keys must be unique across streams for a total order
        if len({h[1] for h in all_hits}) != len(all_hits):
            continue
        assert heap_merge(ss, 10**6) == all_hits
        lt, got = LoserTree(ss), []
        while (h := lt.pop()) is not None:
            got.append(h)
        assert got == all_hits
    print("\nheap merge and loser tree agree with a full sort on random inputs")


if __name__ == "__main__":
    main()
