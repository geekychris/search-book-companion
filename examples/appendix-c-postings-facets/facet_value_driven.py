"""Appendix C: Postings, Scoring, Facets, and the Storage Path
Section: Two exact facet counters > Value-driven counting
Source: book/chapters/appendix-c-postings-facets.adoc, listing at line 552

Counts the `material` facet by intersecting each value's postings with a bitset of the
hits. Book: brass 3, nitrile 2, steel 4, viton 0, missing 2 (d3 and d7), ten postings
read, the same buckets as the document-driven counter. All records are illustrative.

Run: .venv/bin/python examples/appendix-c-postings-facets/facet_value_driven.py
"""


def count_value_driven(matches, value_postings, max_doc):
    hits = bytearray(max_doc)                      # bitset of the match set, O(N) bits
    for d in matches:
        hits[d] = 1
    counts, seen = [], bytearray(max_doc)
    for v, postings in value_postings:             # b values, Σ p_j postings in total
        c = 0
        for d in postings:
            seen[d] = 1
            c += hits[d]
        counts.append(c)
    missing = sum(1 for d in matches if not seen[d])
    return counts, missing


# --- scaffolding: postings of the indexed `material` field ------------------------------
VALUE_POSTINGS = [("brass", [0, 2, 6]), ("nitrile", [1, 6]), ("steel", [1, 2, 4, 6]),
                  ("viton", [5])]
MATCHES = [0, 1, 2, 3, 4, 6, 7]                           # body:valve


def main():
    counts, missing = count_value_driven(MATCHES, VALUE_POSTINGS, max_doc=8)
    read = sum(len(p) for _, p in VALUE_POSTINGS)
    print(", ".join(f"{v} {c}" for (v, _), c in zip(VALUE_POSTINGS, counts))
          + f", missing {missing}")
    print(f"postings read: {read}")
    assert counts == [3, 2, 4, 0] and missing == 2 and read == 10


if __name__ == "__main__":
    main()
