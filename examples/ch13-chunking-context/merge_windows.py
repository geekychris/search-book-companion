"""Merging overlapping sentence-window hits.

Chapter: Chunking and Reconstructing Context
Section: Four units that can differ > Reconstructing context from retrieved units >
Merging overlapping hits
Source: book/chapters/ch13-chunking-context.adoc, listing at line 342

Prints the book's result [(9, 19), (29, 34)] and the token arithmetic at about 22 tokens
per sentence: 462 tokens before merging, 374 after, 88 saved. Sentence ranges are
illustrative.

Run: .venv/bin/python examples/ch13-chunking-context/merge_windows.py
"""


def merge_windows(hits, before=1, after=1, n_sentences=None, gap=0):
    """hits: list of (start_sentence, end_sentence), inclusive."""
    spans = sorted((max(0, s - before),
                    min(n_sentences - 1, e + after) if n_sentences else e + after)
                   for s, e in hits)
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1] + 1 + gap:     # overlapping or adjacent
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [tuple(m) for m in merged]


def main():
    hits = [(10, 14), (13, 18), (30, 33)]
    merged = merge_windows(hits, n_sentences=60)
    print(merged)
    # [(9, 19), (29, 34)]
    assert merged == [(9, 19), (29, 34)]

    per_sentence = 22
    before = sum((e + 1) - (s - 1) + 1 for s, e in hits) * per_sentence
    after = sum(e - s + 1 for s, e in merged) * per_sentence
    print(f"tokens before merge {before}, after {after}, saved {before - after}")
    assert (before, after, before - after) == (462, 374, 88)
    print("gap=10:", merge_windows(hits, n_sentences=60, gap=10))


if __name__ == "__main__":
    main()
