"""Team-draft interleaving of a production ranker and a candidate.

Chapter: Feedback, Exposure, and Optimization
Section: Four tracks of evidence > Interleaving for comparing rankers > Team-draft
interleaving
Source: book/chapters/ch17-feedback.adoc, listing at line 524

Replays the book's worked example with the coin flips fixed to the book's (round 1 the
candidate picks first, rounds 2 and 3 production picks first): merged list [rev C (B),
rev B (A), SB-097 (A), IR-2291 (B), manual §7 (A)]; clicks on rev C and IR-2291 credit
the candidate ("B" in the listing, "Bk" in the book's prose). Then the sign test on the
book's aggregate of 412 vs 338 wins (z = 2.70). Rankings and counts are illustrative.

Run: .venv/bin/python examples/ch17-feedback/team_draft_interleaving.py
"""
import math
import random

def team_draft(ranking_a, ranking_b, length, rng=random):
    merged, team = [], {}
    ia = ib = 0
    while len(merged) < length:
        order = ["A", "B"] if rng.random() < 0.5 else ["B", "A"]
        progressed = False
        for side in order:
            ranking = ranking_a if side == "A" else ranking_b
            idx = ia if side == "A" else ib
            while idx < len(ranking) and ranking[idx] in team:
                idx += 1
            if idx < len(ranking) and len(merged) < length:
                doc = ranking[idx]
                merged.append(doc)
                team[doc] = side
                idx += 1
                progressed = True
            if side == "A":
                ia = idx
            else:
                ib = idx
        if not progressed:
            break
    return merged, team

def credit(clicked_docs, team):
    a = sum(1 for d in clicked_docs if team.get(d) == "A")
    b = sum(1 for d in clicked_docs if team.get(d) == "B")
    return "A" if a > b else "B" if b > a else "tie"


class FixedCoins:
    """Scaffolding: replays fixed coin values (< 0.5 means A picks first)."""

    def __init__(self, values):
        self.values = iter(values)

    def random(self):
        return next(self.values)


def main():
    prod = ["SB-113 rev B", "SB-097", "A17 manual §7", "SB-113 rev C", "IR-2291"]
    cand = ["SB-113 rev C", "SB-113 rev B", "IR-2291", "A17 manual §7", "SB-097"]
    merged, team = team_draft(prod, cand, 5, rng=FixedCoins([0.9, 0.1, 0.1]))
    for pos, doc in enumerate(merged, 1):
        print(f"{pos}. {doc:<14} ({team[doc]})")
    assert merged == ["SB-113 rev C", "SB-113 rev B", "SB-097", "IR-2291", "A17 manual §7"]
    assert [team[d] for d in merged] == ["B", "A", "A", "B", "A"]
    outcome = credit(["SB-113 rev C", "IR-2291"], team)
    print("clicks on rev C and IR-2291 ->", outcome)
    assert outcome == "B"

    wins_b, wins_a, ties = 412, 338, 250
    decisive = wins_a + wins_b
    sd = math.sqrt(decisive * 0.25)
    z = (wins_b - decisive / 2) / sd
    p = math.erfc(abs(z) / math.sqrt(2))
    print(f"sign test: sd {sd:.2f}, z {z:.2f}, two-sided p {p:.3f}, "
          f"effect {(wins_b - wins_a) / decisive:.3f}")
    assert round(sd, 2) == 13.69 and round(z, 2) == 2.70 and round(p, 3) == 0.007


if __name__ == "__main__":
    main()
