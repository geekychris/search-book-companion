"""Paired significance tests on per-query differences: t, randomization, bootstrap.

Chapter: Retrieval and Ranking Experiments
Section: The Cranfield paradigm and its descendants > Statistical significance and power >
Paired tests on per-query differences
Source: book/chapters/ch15-retrieval-experiments.adoc, listing at line 433

Uses the book's twelve NDCG@10 pairs (BM25 baseline A, hybrid B). Prints the means, the
paired t statistic and 95% interval (critical value 2.201 for 11 df, as in the book; scipy
is not required), the exact randomization count over all 4,096 sign assignments (book:
74, p = 0.018), the sampled randomization p from the listing, and the bootstrap interval
with seed 17 (book: about [0.029, 0.117]). The NDCG values are illustrative.

Run: .venv/bin/python examples/ch15-retrieval-experiments/paired_tests.py
"""
import itertools
import math
import random, statistics as st

def randomization_test(a, b, trials=100_000, seed=0):
    rng = random.Random(seed)
    d = [y - x for x, y in zip(a, b)]
    obs = abs(st.mean(d))
    hits = sum(abs(st.mean(v if rng.random() < 0.5 else -v for v in d)) >= obs
               for _ in range(trials))
    return (hits + 1) / (trials + 1)          # add-one keeps p > 0

def bootstrap_ci(a, b, trials=10_000, alpha=0.05, seed=0):
    rng = random.Random(seed)
    d = [y - x for x, y in zip(a, b)]
    means = sorted(st.mean(rng.choices(d, k=len(d))) for _ in range(trials))
    return means[int(trials * alpha / 2)], means[int(trials * (1 - alpha / 2)) - 1]


A = [0.53, 0.71, 0.40, 0.88, 0.62, 0.35, 0.90, 0.47, 0.58, 0.66, 0.29, 0.74]
B = [0.69, 0.70, 0.55, 0.91, 0.60, 0.52, 0.93, 0.61, 0.57, 0.80, 0.41, 0.72]


def main():
    d = [y - x for x, y in zip(A, B)]
    n = len(d)
    dbar, s = st.mean(d), st.stdev(d)
    se = s / math.sqrt(n)
    t = dbar / se
    print(f"means A {st.mean(A):.3f}  B {st.mean(B):.3f}  d̄ {dbar:.4f}  s {s:.4f}  se {se:.4f}")
    print(f"paired t = {t:.2f}, 95% CI [{dbar - 2.201 * se:.3f}, {dbar + 2.201 * se:.3f}]")
    # Mean B is exactly 8.01 / 12 = 0.6675; the book rounds half up to 0.668, Python's
    # float rounding gives 0.667. Same value, different rounding.
    assert round(st.mean(A), 3) == 0.594 and abs(st.mean(B) - 0.6675) < 1e-9
    assert round(t, 2) == 3.21

    # Exact randomization: enumerate all 2^12 sign assignments (rounded to avoid float ties).
    obs = round(abs(dbar), 9)
    extreme = sum(round(abs(sum(sg * v for sg, v in zip(signs, d)) / n), 9) >= obs
                  for signs in itertools.product((1, -1), repeat=n))
    print(f"exact randomization: {extreme} of {2 ** n} assignments, p = {extreme / 2 ** n:.3f}"
          "  (book: 74 of 4,096, p = 0.018)")
    assert extreme == 74

    p = randomization_test(A, B)
    print(f"sampled randomization test (100,000 flips, seed 0): p = {p:.4f}")
    lo, hi = bootstrap_ci(A, B, seed=17)
    print(f"bootstrap 95% CI (seed 17): [{lo:.3f}, {hi:.3f}]  (book: about [0.029, 0.117])")
    assert (round(lo, 3), round(hi, 3)) == (0.029, 0.117)


if __name__ == "__main__":
    main()
