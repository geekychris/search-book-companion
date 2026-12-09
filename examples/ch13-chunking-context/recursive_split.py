"""Recursive splitting: sections, then paragraphs, lines, sentences, words.

Chapter: Chunking and Reconstructing Context
Section: Four units that can differ > Chunking strategies > Recursive splitting
Source: book/chapters/ch13-chunking-context.adoc, listing at line 170

Splits a short SB-113 revision B document (built from corpus/a17 plus illustrative
filler sections) with a 60-token limit and whitespace token counting, and checks the
book's claim: because the instruction and its applicability qualifier sit in one
paragraph, a paragraph-first splitter keeps them in the same chunk. ``hard_cut`` is not
in the listing; a minimal version is added as scaffolding.

Run: .venv/bin/python examples/ch13-chunking-context/recursive_split.py
"""
import json
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def hard_cut(text, max_tokens, count_tokens):
    """Scaffolding (not in the book): cut on whitespace every max_tokens tokens."""
    words = text.split()
    return [" ".join(words[i:i + max_tokens]) for i in range(0, len(words), max_tokens)]


def recursive_split(text, max_tokens, separators, count_tokens):
    """Split text into pieces of at most max_tokens, preferring earlier separators."""
    if count_tokens(text) <= max_tokens:
        return [text]
    if not separators:                      # last resort: hard cut
        return hard_cut(text, max_tokens, count_tokens)
    sep, rest = separators[0], separators[1:]
    parts = text.split(sep)
    chunks, current = [], ""
    for part in parts:
        candidate = part if not current else current + sep + part
        if count_tokens(candidate) <= max_tokens:
            current = candidate
            continue
        if current:
            chunks.append(current)
        # the part alone may still be too large: recurse with finer separators
        if count_tokens(part) > max_tokens:
            chunks.extend(recursive_split(part, max_tokens, rest, count_tokens))
            current = ""
        else:
            current = part
    if current:
        chunks.append(current)
    return chunks

SEPARATORS = ["\n## ", "\n\n", "\n", ". ", " "]


def main():
    rev_b = next(json.loads(l) for l in CORPUS.open(encoding="utf-8")
                 if json.loads(l)["revision_id"] == "SB-113@B")
    instruction = "Replace seal A17-004S with the cold-rated seal."
    qualifier = ("This procedure applies only to units built before 2024-03-01. "
                 "For later units, see SB-113 revision C.")
    doc = (f"# SB-113 rev B: {rev_b['title']['en']}\n"
           "## Symptoms and diagnosis\n"
           + " ".join(["Units fail to restart after an overnight cold soak and the seal shows "
                       "shrinkage at the heater flange."] * 4) + "\n\n"
           + rev_b["body"]["en"] + "\n"
           "## Procedure\n" + instruction + " " + qualifier + "\n\n"
           "## Parts list\n" + "\n".join(f"Item {i}: seal kit component {i}, quantity 1."
                                          for i in range(1, 15)))
    count = lambda t: len(t.split())
    chunks = recursive_split(doc, 60, SEPARATORS, count)
    print(f"{count(doc)} tokens -> {len(chunks)} chunks (limit 60)")
    for i, c in enumerate(chunks):
        print(f"  chunk {i}: {count(c):>3} tokens | {c[:70]!r}")
    assert all(count(c) <= 60 for c in chunks)
    together = [c for c in chunks if instruction in c and qualifier in c]
    print("instruction and qualifier in the same chunk:", bool(together))
    assert together


if __name__ == "__main__":
    main()
