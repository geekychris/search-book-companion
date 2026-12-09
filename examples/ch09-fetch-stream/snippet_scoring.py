"""Chapter 9, Match, Fetch, Enrich, and Stream.
Section: Two phases: match, then fetch > Query-biased snippets >
Worked example: scoring four sentences.
Source: book/chapters/ch09-fetch-stream.adoc, listing at line 598.

Scores the book's four sentences for the query ``cold-soak restart A17`` (term weights
cold-soak 2.0, restart 1.2, A17 1.5; A17-004 does not match A17; "cold soak" counts as
cold-soak) with Lucene's passage formula, finds each match's sentence by binary search
over the stored sentence offsets, and prints the two-passage snippet. The book's table:
S1 0.8587, S2 2.3951, S3 1.8727, S4 0; snippet = S2 and S3. Text is illustrative.

Run: .venv/bin/python examples/ch09-fetch-stream/snippet_scoring.py
"""
import math
import re
from bisect import bisect_right

K1, B, PIVOT = 1.2, 0.75, 87.0

def passage_score(sentence, start, tf, weights):
    n = K1 * ((1 - B) + B * len(sentence) / PIVOT)
    base = sum(weights[t] * f / (f + n) for t, f in tf.items())
    return base * (1 + 1 / math.log(PIVOT + start))

def snippet(sentences, offsets, matches, weights, n=2):
    # matches: list of (term, char_offset); offsets: sorted list of (start, end)
    starts = [s for s, _ in offsets]
    per_sentence = {}
    for term, off in matches:
        i = bisect_right(starts, off) - 1           # binary search
        per_sentence.setdefault(i, {}).setdefault(term, 0)
        per_sentence[i][term] += 1
    scored = sorted(((passage_score(sentences[i], offsets[i][0], tf, weights), i)
                     for i, tf in per_sentence.items()), reverse=True)[:n]
    return [sentences[i] for _, i in sorted(scored, key=lambda x: x[1])]


# ---------------------------------------------------------------- scaffolding
SENTENCES = [
    "Assembly A17 units were returned from three northern depots after winter service.",
    "Technicians observed a cold-soak restart failure when the A17 heater relay was energised below -30 C.",
    "A restart after a cold soak succeeded once seal A17-004 was replaced.",
    "See SB-113 revision C for the approved procedure, which supersedes revision B.",
]
WEIGHTS = {"cold-soak": 2.0, "restart": 1.2, "a17": 1.5}
TERM_RE = {"cold-soak": r"\bcold[- ]soak\b", "restart": r"\brestart\b", "a17": r"\bA17\b(?!-)"}
BOOK = {"S1": 0.8587, "S2": 2.3951, "S3": 1.8727, "S4": 0.0}
BOOK_STARTS, BOOK_LENGTHS = [0, 82, 184, 254], [81, 101, 69, 78]


def main():
    text = " ".join(SENTENCES)
    offsets, pos = [], 0
    for s in SENTENCES:
        offsets.append((pos, pos + len(s)))
        pos += len(s) + 1
    print("starts", [s for s, _ in offsets], "lengths", [len(s) for s in SENTENCES],
          "(book: starts 0, 82, 184, 254; lengths 81, 101, 69, 78)")
    matches = sorted((term, m.start()) for term, rx in TERM_RE.items()
                     for m in re.finditer(rx, text, flags=re.I))
    print("matches:", matches)

    mismatches = []
    for i, (s, (start, _)) in enumerate(zip(SENTENCES, offsets)):
        tf = {}
        for term, off in matches:
            if start <= off < start + len(s):
                tf[term] = tf.get(term, 0) + 1
        score = passage_score(s, start, tf, WEIGHTS) if tf else 0.0
        label = f"S{i + 1}"
        same = round(score, 4) == BOOK[label]
        print(f"{label}: terms {sorted(tf)} score {score:.4f} (book {BOOK[label]}){'' if same else '  <-- differs'}")
        if not same:
            mismatches.append((label, BOOK[label], round(score, 4)))

    chosen = snippet(SENTENCES, offsets, matches, WEIGHTS)
    print("snippet:", " ".join(chosen))
    assert chosen == SENTENCES[1:3]
    if [len(s) for s in SENTENCES] != BOOK_LENGTHS or [s for s, _ in offsets] != BOOK_STARTS:
        print("NOTE: the sentence lengths or starts differ from the book's table")
    assert not mismatches, mismatches


if __name__ == "__main__":
    main()
