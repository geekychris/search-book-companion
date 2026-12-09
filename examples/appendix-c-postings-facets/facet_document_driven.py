"""Appendix C: Postings, Scoring, Facets, and the Storage Path
Section: Two exact facet counters > Document-driven counting
Source: book/chapters/appendix-c-postings-facets.adoc, listing at line 525

Counts the `material` facet over the seven documents matching `valve` by visiting each
hit's ordinals. Book: brass 3, nitrile 2, steel 4, viton 0, missing 2, nine value
visits; the dense array and the hash map agree. All records are illustrative.

Run: .venv/bin/python examples/appendix-c-postings-facets/facet_document_driven.py
"""


def count_document_driven(matches, doc_ords, num_ords, dense=True):
    counts = [0] * num_ords if dense else {}       # dense: O(b) to allocate and zero
    missing = 0
    for d in matches:                              # h hits
        ords = doc_ords[d]
        if not ords:
            missing += 1
        for o in ords:                             # v value visits in total
            if dense:
                counts[o] += 1
            else:
                counts[o] = counts.get(o, 0) + 1
    return counts, missing


# --- scaffolding: the miniature corpus's `material` doc values ---------------------------
VALUES = ["brass", "nitrile", "steel", "viton"]           # ordinals 0..3, sorted
DOC_ORDS = {0: [0], 1: [1, 2], 2: [0, 2], 3: [], 4: [2], 5: [3], 6: [0, 1, 2], 7: []}
MATCHES = [0, 1, 2, 3, 4, 6, 7]                           # body:valve


def main():
    counts, missing = count_document_driven(MATCHES, DOC_ORDS, len(VALUES))
    visits = sum(len(DOC_ORDS[d]) for d in MATCHES)
    print(", ".join(f"{v} {c}" for v, c in zip(VALUES, counts)) + f", missing {missing}")
    print(f"value visits: {visits}; bucket sum {sum(counts)} over {len(MATCHES)} hits")
    sparse, missing2 = count_document_driven(MATCHES, DOC_ORDS, len(VALUES), dense=False)
    print(f"hash-map variant: {dict(sorted(sparse.items()))}, missing {missing2}")
    assert counts == [3, 2, 4, 0] and missing == 2 and visits == 9
    assert [sparse.get(o, 0) for o in range(4)] == counts and missing2 == 2


if __name__ == "__main__":
    main()
