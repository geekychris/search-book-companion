"""Chapter 7, Ranking at Scale and the Feature Lifecycle.
Section: The path of a query through ranking > Cold start and the third-position slot >
Epsilon-greedy and Thompson sampling.
Source: book/chapters/ch07-ranking-features.adoc, listing at line 910.

Thompson sampling for slot 3 between the incumbent SB-113 rev B (30 clicks in 100
examinations, uniform prior: Beta(31, 71), mean 0.304) and rev C (3 in 20: Beta(4, 18),
mean 0.182), with the selection propensity estimated by simulation for logging.
The book states: rev C wins "about one in ten" draws (simulation, 200,000 draws,
seed 7); standard deviations about 0.08 (rev C) and 0.045 (rev B); shrinkage with a
Beta(3, 9) prior moves the mean to 0.156 after 2 of 20 and 0.203 after 40 of 200.
Counts are illustrative.

Run: .venv/bin/python examples/ch07-ranking-features/thompson_slot.py
"""
import math
import random

def choose_slot(candidates, rng=random.Random(7)):
    """candidates: dict item -> (clicks, examinations, prior_a, prior_b).
    Returns chosen item and its selection propensity estimated by simulation."""
    def draw(c):
        clicks, exams, a, b = candidates[c]
        return rng.betavariate(a + clicks, b + exams - clicks)
    chosen = max(candidates, key=draw)
    # Thompson sampling has no closed-form propensity; estimate it for logging.
    wins = {c: 0 for c in candidates}
    for _ in range(2000):
        wins[max(candidates, key=draw)] += 1
    return chosen, wins[chosen] / 2000


def beta_stats(a, b):
    return a / (a + b), math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))


def main():
    candidates = {"SB-113 rev B": (30, 100, 1, 1), "SB-113 rev C": (3, 20, 1, 1)}
    for name, (c, n, a, b) in candidates.items():
        mean, sd = beta_stats(a + c, b + n - c)
        print(f"{name}: Beta({a + c}, {b + n - c}) mean {mean:.3f} sd {sd:.3f}")
    mb, sb = beta_stats(31, 71)
    mc, sc = beta_stats(4, 18)
    assert round(mb, 3) == 0.304 and round(mc, 3) == 0.182
    assert round(sc, 2) == 0.08 and round(sb, 3) == 0.045

    for round_no in range(1, 4):
        chosen, propensity = choose_slot(candidates)
        print(f"round {round_no}: show {chosen}, logged propensity {propensity:.3f}")

    rng = random.Random(7)
    n = 200_000
    c_wins = sum(rng.betavariate(4, 18) > rng.betavariate(31, 71) for _ in range(n))
    share = c_wins / n
    print(f"rev C wins {share:.3f} of {n:,} draws, seed 7 (book: about one in ten)")
    assert 0.07 < share < 0.13

    for clicks, exams, book in [(2, 20, 0.156), (40, 200, 0.203)]:
        mean = (3 + clicks) / (3 + 9 + exams)
        print(f"Beta(3, 9) prior + {clicks}/{exams} -> Beta({3 + clicks}, {9 + exams - clicks}) "
              f"mean {mean:.3f} (book {book})")
        assert round(mean, 3) == book


if __name__ == "__main__":
    main()
