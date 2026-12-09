"""Appendix F: Scout Labs Implementation Notes
Section: CYK with a probabilistic grammar, as code
Source: book/chapters/appendix-f-scout-implementation.adoc, listing at line 224

Viterbi CYK over the toy PCFG for "I love the new iPhone". Book: Nom 0.21 over "new
iPhone", NP 0.126 over "the new iPhone", VP 0.126 over "love the new iPhone", S 0.0504
over the sentence, and the tree in the listing's comment. The grammar is illustrative.

Run: .venv/bin/python examples/appendix-f-scout-implementation/cyk_pcfg.py
"""
from collections import defaultdict

# Illustrative toy grammar in Chomsky normal form. Not Scout Labs' grammar.
BINARY = [  # (parent, left, right, probability)
    ("S", "NP", "VP", 1.0),
    ("VP", "V", "NP", 1.0),
    ("NP", "Det", "Nom", 0.6),
    ("Nom", "Adj", "Nom", 0.3),
]
LEXICAL = {  # word -> [(preterminal, probability)]
    "i": [("NP", 0.4)],
    "love": [("V", 1.0)],
    "the": [("Det", 1.0)],
    "new": [("Adj", 1.0)],
    "iphone": [("Nom", 0.7)],
}

def cyk(words):
    n = len(words)
    best = defaultdict(dict)   # (i, j) -> {label: (prob, backpointer)}
    for i, w in enumerate(words):
        for label, p in LEXICAL.get(w.lower(), []):
            best[i, i + 1][label] = (p, w)
    for span in range(2, n + 1):
        for i in range(0, n - span + 1):
            j = i + span
            for k in range(i + 1, j):
                for parent, left, right, p in BINARY:
                    if left in best[i, k] and right in best[k, j]:
                        q = p * best[i, k][left][0] * best[k, j][right][0]
                        if q > best[i, j].get(parent, (0.0,))[0]:
                            best[i, j][parent] = (q, (k, left, right))
    return best

def tree(best, i, j, label):
    p, bp = best[i, j][label]
    if isinstance(bp, str):
        return (label, bp)
    k, left, right = bp
    return (label, tree(best, i, k, left), tree(best, k, j, right))

chart = cyk("I love the new iPhone".split())
# chart[0, 5]["S"][0] == 0.0504
# tree(chart, 0, 5, "S") ==
#   ('S', ('NP', 'I'), ('VP', ('V', 'love'),
#     ('NP', ('Det', 'the'), ('Nom', ('Adj', 'new'), ('Nom', 'iPhone')))))


def main():
    cells = {"Nom over 'new iPhone'": chart[3, 5]["Nom"][0],
             "NP over 'the new iPhone'": chart[2, 5]["NP"][0],
             "VP over 'love the new iPhone'": chart[1, 5]["VP"][0],
             "S over the sentence": chart[0, 5]["S"][0]}
    for name, p in cells.items():
        print(f"{name:<32} {p:.4f}")
    t = tree(chart, 0, 5, "S")
    print(t)
    assert [round(p, 6) for p in cells.values()] == [0.21, 0.126, 0.126, 0.0504]
    assert t == ('S', ('NP', 'I'), ('VP', ('V', 'love'),
                 ('NP', ('Det', 'the'), ('Nom', ('Adj', 'new'), ('Nom', 'iPhone')))))


if __name__ == "__main__":
    main()
