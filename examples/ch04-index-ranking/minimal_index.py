"""Chapter 4, Index Construction, Compression, and Lexical Ranking.
Section: A minimal inverted index.
Source: book/chapters/ch04-index-ranking.adoc, listing at line 19.

Builds the book's smallest positional index (term -> [(doc_id, positions)]) over the
English title and body of every record in corpus/a17 that has English text, then
prints the dictionary size, the average length, and the postings of a few terms,
showing that every posting list comes out sorted by doc ID with no extra work.
Records are illustrative.

Run: .venv/bin/python examples/ch04-index-ranking/minimal_index.py
"""
import json
from collections import defaultdict
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def analyze(text):
    """Stand-in for the analyzer of chapter 2: lowercase, split on non-alphanumerics,
    keep hyphenated identifiers that contain a digit (A17-004, SB-113) whole."""
    import re
    out = []
    for raw in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text):
        if "-" in raw and any(c.isdigit() for c in raw):
            out.append(raw.lower())
        else:
            out.extend(p.lower() for p in raw.split("-"))
    return out

def build_index(docs):
    index = defaultdict(list)            # term -> [(doc_id, [positions])]
    lengths = {}
    for doc_id, text in enumerate(docs):  # doc IDs arrive in increasing order
        positions = defaultdict(list)
        tokens = analyze(text)
        for pos, term in enumerate(tokens):
            positions[term].append(pos)
        for term, plist in positions.items():
            index[term].append((doc_id, plist))
        lengths[doc_id] = len(tokens)
    return dict(sorted(index.items())), lengths


def main():
    records = [json.loads(l) for l in open(CORPUS, encoding="utf-8")]
    records = [r for r in records if "en" in r["body"]]
    docs = [r["title"].get("en", "") + "\n" + r["body"]["en"] for r in records]
    index, lengths = build_index(docs)
    print(f"{len(docs)} English documents, {len(index)} terms, "
          f"average length {sum(lengths.values()) / len(lengths):.1f} tokens")
    for term in ["a17-004", "sb-113", "cold", "soak", "inhibit"]:
        plist = index.get(term, [])
        print(f"{term:<8} df={len(plist):<3}", "  ".join(
            f"{records[d]['revision_id']}:{p}" for d, p in plist[:6]),
            "..." if len(plist) > 6 else "")
        doc_ids = [d for d, _ in plist]
        assert doc_ids == sorted(doc_ids)          # sorted postings for free
    assert "a17-004" in index and "004" not in index   # identifiers kept whole
    print("all posting lists sorted by doc ID:",
          all([d for d, _ in pl] == sorted(d for d, _ in pl) for pl in index.values()))


if __name__ == "__main__":
    main()
