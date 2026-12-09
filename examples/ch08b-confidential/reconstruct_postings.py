"""Chapter 8b, Searching Confidential Content.
Section: Four observers > What an index reveals without the documents >
Worked example: reconstructing clause 7.2 of C-2291.
Source: book/chapters/ch08b-confidential.adoc, listing at line 89.

Indexes the book's clause from restricted contract C-2291 ("Kaltwerk shall supply the
A17-004 seal at EUR 41.20 per unit until 31 March 2027.") with positions, prints the
postings, and inverts them with the book's ``reconstruct``. Configuration A (lowercase,
part numbers whole, stop words kept) returns the sentence; configuration B (Lucene's
English stop words and Porter stemming) returns the book's
"kaltwerk shall suppli _ a17-004 seal _ eur 41.20 per unit until 31 march 2027";
configuration C (no positions) leaves only a bag of words. The clause is illustrative.
Configuration B's stemmer here is Porter step 1c (y -> i after a consonant), the only
Porter rule that changes any token of this sentence.

Run: .venv/bin/python examples/ch08b-confidential/reconstruct_postings.py
"""
import re
from collections import defaultdict

def reconstruct(postings):
    """postings: term -> list of (doc_id, [positions]). Returns doc_id -> token list."""
    by_doc = defaultdict(dict)
    for term, plist in postings.items():
        for doc_id, positions in plist:
            for p in positions:
                by_doc[doc_id].setdefault(p, []).append(term)   # stacked tokens share p
    out = {}
    for doc_id, slots in by_doc.items():
        last = max(slots)
        out[doc_id] = ["/".join(slots[p]) if p in slots else "_" for p in range(last + 1)]
    return out


# ---------------------------------------------------------------- scaffolding
CLAUSE = "Kaltwerk shall supply the A17-004 seal at EUR 41.20 per unit until 31 March 2027."
LUCENE_EN_STOP = set("""a an and are as at be but by for if in into is it no not of on or such
    that the their then there these they this to was will with""".split())


def tokens(text):
    return [t.lower() for t in re.findall(r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*", text)]


def porter_1c(w):
    return w[:-1] + "i" if len(w) > 2 and w.endswith("y") and w[-2] not in "aeiou" else w


def index(text, doc="C-2291", stop=False, stem=False):
    postings = defaultdict(list)
    per = defaultdict(list)
    for pos, t in enumerate(tokens(text)):
        if stop and t in LUCENE_EN_STOP:
            continue                      # position increment preserved: a gap
        per[porter_1c(t) if stem else t].append(pos)
    for t, pl in per.items():
        postings[t].append((doc, pl))
    return dict(sorted(postings.items()))


def main():
    a = index(CLAUSE)
    print("Configuration A postings:")
    for t, pl in a.items():
        print(f"  {t:<9} -> {pl[0][0]}:{pl[0][1]}")
    ra = reconstruct(a)["C-2291"]
    print("Configuration A:", ra)
    assert ra == ['kaltwerk', 'shall', 'supply', 'the', 'a17-004', 'seal', 'at',
                  'eur', '41.20', 'per', 'unit', 'until', '31', 'march', '2027']

    rb = " ".join(reconstruct(index(CLAUSE, stop=True, stem=True))["C-2291"])
    print("Configuration B:", rb)
    assert rb == "kaltwerk shall suppli _ a17-004 seal _ eur 41.20 per unit until 31 march 2027"

    c = {t: len(pl[0][1]) for t, pl in a.items()}       # frequencies, no positions
    print("Configuration C (bag of words):", sorted(c))
    assert len(c) == 15


if __name__ == "__main__":
    main()
