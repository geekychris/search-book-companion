"""Appendix C: Postings, Scoring, Facets, and the Storage Path
Section: Fuzzy search: `valev` > Levenshtein automata
Source: book/chapters/appendix-c-postings-facets.adoc, listing at line 327

Intersects the 46 sorted terms of the miniature corpus's `body` field with the
distance-2 automaton of `valev`, skipping every term that shares a dead prefix.
Book: accepts value (2), valve (1), valves (2) and examines 44 terms; without
transpositions `valve` is at distance 2. All records are illustrative.

Run: .venv/bin/python examples/appendix-c-postings-facets/fuzzy_valev.py
"""
import bisect
import re


def step(row, prev_row, q, c, c_prev, k, transpositions):
    """One transition: the DP row after reading character c. None means a dead state."""
    new = [row[0] + 1]
    for i in range(1, len(q) + 1):
        cost = min(row[i] + 1, new[i - 1] + 1, row[i - 1] + (q[i - 1] != c))
        if transpositions and prev_row is not None and i > 1 \
                and q[i - 1] == c_prev and q[i - 2] == c:
            cost = min(cost, prev_row[i - 2] + 1)      # adjacent swap counts as one edit
        new.append(cost)
    return new if min(new) <= k else None


def fuzzy_terms(q, terms, k=2, transpositions=True):
    """Intersect the sorted list `terms` with the distance-k automaton of q."""
    out, examined, i = [], 0, 0
    while i < len(terms):
        t = terms[i]; examined += 1
        row, prev, c_prev, dead_at = list(range(len(q) + 1)), None, None, None
        for j, c in enumerate(t):
            nxt = step(row, prev, q, c, c_prev, k, transpositions)
            if nxt is None:
                dead_at = j + 1
                break
            prev, row, c_prev = row, nxt, c
        if dead_at is None:
            if row[-1] <= k:
                out.append((t, row[-1]))
            i += 1
        else:                                          # skip every term with this dead prefix
            i = bisect.bisect_left(terms, t[:dead_at] + "￿", i + 1)
    return out, examined


# --- scaffolding: the miniature corpus and the chapter 4 analyzer (no stemming) ---------
BODIES = [
    "Pressure valve on A17 sticks after cold soak",
    "Replace the A17-004 seal, then test the pressure valve",
    "Valve seat worn; valve body cracked at the A17 inlet",
    "Heater A17-004 warms the valve housing before restart",
    "Valve pressure drops when the heater relay fails",
    "Check valves for A17 now ship with Viton seals",
    "Relief valve set value drifts at low pressure",
    "Inspect the pressure gauge and the bypass valve",
]


def analyze(text):
    out = []
    for raw in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text):
        if "-" in raw and any(c.isdigit() for c in raw):
            out.append(raw.lower())
        else:
            out.extend(p.lower() for p in raw.split("-"))
    return out


def main():
    terms = sorted({t for b in BODIES for t in analyze(b)})
    print(f"{len(terms)} distinct terms in body")
    out, examined = fuzzy_terms("valev", terms, k=2)
    print(f"valev, k=2, transpositions on: {out}; examined {examined}")
    off, _ = fuzzy_terms("valev", terms, k=2, transpositions=False)
    print(f"transpositions off: {off}")
    assert len(terms) == 46
    assert dict(out) == {"value": 2, "valve": 1, "valves": 2}
    assert examined == 44
    assert dict(off)["valve"] == 2


if __name__ == "__main__":
    main()
