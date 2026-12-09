"""Chapter 6, Query Modulation as an Executable Pipeline.
Section: Three kinds of input > The stage catalogue > Identifier protection.
Source: book/chapters/ch06-query-modulation.adoc, listing at line 211.

Detects identifiers with patterns and keeps only those found in master data. Prints
the book's example (book: [{'kind': 'assembly', 'text': 'A17', 'start': 27, 'end': 30}])
and runs the same function with a catalogue built from the parts and assemblies in
corpus/a17, including A99, which fits the pattern but is not an assembly.
Records are illustrative.

Run: .venv/bin/python examples/ch06-query-modulation/identifier_protection.py
"""
import json
import re
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"

PATTERNS = {
    "part":     re.compile(r"\bA\d{2}-\d{3}\b", re.I),
    "assembly": re.compile(r"\bA\d{2}\b(?!-)", re.I),
    "bulletin": re.compile(r"\bSB-\d{3}(?:\s*rev\s*[A-Z])?\b", re.I),
}
def protect(query, catalogue):
    spans = []
    for kind, pat in PATTERNS.items():
        for m in pat.finditer(query):
            text = m.group(0).upper()
            if kind != "bulletin" and text not in catalogue:
                continue                      # pattern match but not a real id: leave unprotected
            spans.append({"kind": kind, "text": text, "start": m.start(), "end": m.end()})
    return spans


def main():
    got = protect("approved cold-soak fix for A17", {"A17", "A17-004", "A17-011"})
    print(got)
    assert got == [{'kind': 'assembly', 'text': 'A17', 'start': 27, 'end': 30}]

    records = [json.loads(l) for l in open(CORPUS, encoding="utf-8")]
    catalogue = {c for r in records for c in r["components"] + r["assemblies"]}
    print(f"catalogue from corpus/a17: {sorted(catalogue)}")
    for q in ["A17-004 seal SB-113 rev C", "a17-040 vs A17-004", "A99 chiller and A12 manual",
              "A17-0O4 heater"]:
        print(f"  {q!r:32} -> {[(s['kind'], s['text']) for s in protect(q, catalogue)]}")
    assert protect("A99 chiller", catalogue) == []


if __name__ == "__main__":
    main()
