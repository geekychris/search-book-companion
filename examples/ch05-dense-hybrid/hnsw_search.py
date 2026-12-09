"""Chapter 5, Dense, Learned Sparse, and Hybrid Retrieval.
Section: One query, two coordinate systems > Approximate nearest-neighbour indexes >
HNSW: hierarchical navigable small-world graphs.
Source: book/chapters/ch05-dense-hybrid.adoc, listing at line 419.

The book's listing is the search half of HNSW. The scaffolding adds a small
"HNSW-lite" builder as the chapter describes it (random level floor(-ln U * m_L),
insertion with the same search and an efConstruction beam, M links per node, 2M on
layer 0, diversity heuristic) over a seeded 2-D toy set of 140 points with M = 4, then
runs ``hnsw_search`` with efSearch = 8 and compares the top 3 with exact search.
It also prints the layer-assignment table for M = 16 (book: U = 0.5 -> 0, 0.05 -> 1,
0.02 -> 1, 0.003 -> 2, 0.0002 -> 3). Points are synthetic.

Run: .venv/bin/python examples/ch05-dense-hybrid/hnsw_search.py
"""
import heapq
import math
import random

def search_layer(q, entry_ids, ef, layer, dist, neighbours):
    visited = set(entry_ids)
    cand = [(dist(q, e), e) for e in entry_ids]          # min-heap by distance
    heapq.heapify(cand)
    best = [(-d, e) for d, e in cand]                    # max-heap of current results
    heapq.heapify(best)
    while cand:
        d, c = heapq.heappop(cand)
        if d > -best[0][0]:                              # closest candidate worse than worst result
            break
        for n in neighbours(c, layer):
            if n in visited:
                continue
            visited.add(n)
            dn = dist(q, n)
            if len(best) < ef or dn < -best[0][0]:
                heapq.heappush(cand, (dn, n))
                heapq.heappush(best, (-dn, n))
                if len(best) > ef:
                    heapq.heappop(best)
    return sorted((-d, e) for d, e in best)

def hnsw_search(q, k, ef_search, entry, top_layer, dist, neighbours):
    ep = [entry]
    for layer in range(top_layer, 0, -1):
        ep = [search_layer(q, ep, 1, layer, dist, neighbours)[0][1]]
    return search_layer(q, ep, max(ef_search, k), 0, dist, neighbours)[:k]


# ---------------------------------------------------------------- scaffolding: HNSW-lite build
class HNSWLite:
    def __init__(self, points, M=4, ef_construction=32, seed=7):
        self.p, self.M, self.efc = points, M, ef_construction
        self.rng = random.Random(seed)
        self.mL = 1 / math.log(M)
        self.links = []                       # node -> {layer: [neighbours]}
        self.entry, self.top = None, -1
        for i in range(len(points)):
            self.insert(i)

    def dist(self, q, i):
        x, y = self.p[i]
        return math.hypot(q[0] - x, q[1] - y)

    def neighbours(self, i, layer):
        return self.links[i].get(layer, [])

    def select(self, node, cands, m):
        """Diversity heuristic: keep c only if it is closer to node than to any kept neighbour."""
        kept = []
        for d, c in sorted(cands):
            if all(d < math.dist(self.p[c], self.p[k]) for k in kept):
                kept.append(c)
            if len(kept) == m:
                break
        return kept

    def insert(self, i):
        level = int(-math.log(1 - self.rng.random()) * self.mL)
        self.links.append({l: [] for l in range(level + 1)})
        if self.entry is None:
            self.entry, self.top = i, level
            return
        q, ep = self.p[i], [self.entry]
        for layer in range(self.top, level, -1):
            ep = [search_layer(q, ep, 1, layer, self.dist, self.neighbours)[0][1]]
        for layer in range(min(level, self.top), -1, -1):
            found = search_layer(q, ep, self.efc, layer, self.dist, self.neighbours)
            m = 2 * self.M if layer == 0 else self.M
            self.links[i][layer] = self.select(i, found, m)
            for n in self.links[i][layer]:
                nb = self.links[n][layer] + [i]
                if len(nb) > m:
                    nb = self.select(n, [(math.dist(self.p[n], self.p[x]), x) for x in nb], m)
                self.links[n][layer] = nb
            ep = [e for _, e in found]
        if level > self.top:
            self.entry, self.top = i, level


def main():
    m_l = 1 / math.log(16)
    print(f"M = 16, m_L = {m_l:.4f}")
    book = {0.5: 0, 0.05: 1, 0.02: 1, 0.003: 2, 0.0002: 3}
    for u, layer in book.items():
        got = math.floor(-math.log(u) * m_l)
        print(f"  U = {u:<7} -ln(U) x m_L = {-math.log(u) * m_l:.2f}  top layer {got}")
        assert got == layer

    rng = random.Random(42)
    pts = [(rng.random(), rng.random()) for _ in range(140)]
    g = HNSWLite(pts, M=4)
    sizes = [sum(1 for l in g.links if layer in l) for layer in range(g.top + 1)]
    print(f"toy graph: 140 points, M = 4, layers 0..{g.top}, nodes per layer {sizes}")

    recalls = []
    for qi in range(50):
        q = (rng.random(), rng.random())
        exact = sorted(range(len(pts)), key=lambda i: g.dist(q, i))[:3]
        got = hnsw_search(q, 3, 8, g.entry, g.top, g.dist, g.neighbours)
        recalls.append(len(set(exact) & {e for _, e in got}) / 3)
        if qi == 0:
            print(f"query {tuple(round(c, 3) for c in q)}: HNSW top 3 {[e for _, e in got]}, "
                  f"exact top 3 {exact}")
    r = sum(recalls) / len(recalls)
    print(f"recall@3 over 50 queries with efSearch = 8: {r:.3f}")
    assert r > 0.8


if __name__ == "__main__":
    main()
