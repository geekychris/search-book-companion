"""Fellegi-Sunter weights, posterior and cost-based decision.

Chapter: Matching, Graphs, and Standing Queries
Section: Search without a search box > Entity resolution > Thresholds, review bands, and
asymmetric costs
Source: book/chapters/ch10-matching-graphs-standing.adoc, listing at line 168

Prints the total weight W, P(match) and the cheapest action for the book's three
candidate pairs P1, P2 and P3 (the listing itself prints P1: "15.35 0.995 match").
Supplier names, m/u probabilities and costs are illustrative.

Run: .venv/bin/python examples/ch10-matching-graphs-standing/fellegi_sunter_decision.py
"""
import math

FIELDS = {            # m, u
    "name":     (0.95, 0.01),
    "country":  (0.98, 0.30),
    "postcode": (0.90, 0.002),
    "vat":      (0.85, 0.0001),
    "phone":    (0.70, 0.0005),
}

def weight(field, agrees):
    if agrees is None:                       # missing on either side
        return 0.0
    m, u = FIELDS[field]
    return math.log2(m / u) if agrees else math.log2((1 - m) / (1 - u))

def posterior(comparison, candidates_per_record=200):
    w = sum(weight(f, a) for f, a in comparison.items())
    log_odds = w - math.log2(candidates_per_record - 1)
    odds = 2 ** log_odds
    return w, odds / (1 + odds)

def decide(p, c_false_match=50, c_missed=5, c_review=1):
    costs = {"match": (1 - p) * c_false_match, "reject": p * c_missed, "review": c_review}
    return min(costs, key=costs.get)


def main():
    p1 = {"name": True, "country": True, "postcode": True, "vat": None, "phone": False}
    w, p = posterior(p1)
    print(round(w, 2), round(p, 3), decide(p))   # 15.35 0.995 match
    # The book's comment says 15.35 (the sum of the per-field weights rounded to two
    # places: 6.57 + 1.71 + 8.81 - 1.74). Summed unrounded, W = 15.3552, which rounds to
    # 15.36. Recorded in examples/DISCREPANCIES.md.
    print(f"  exact W = {w:.4f} (book prints 15.35)")
    assert abs(w - 15.35) < 0.01 and (round(p, 3), decide(p)) == (0.995, "match")

    # The other two candidates from the book's table (scaffolding, not in the listing).
    p2 = {"name": True, "country": False, "postcode": False, "vat": False, "phone": False}
    p3 = {"name": True, "country": True, "postcode": None, "vat": None, "phone": None}
    for label, comp, book_w, book_p, book_action in [
            ("P2", p2, -6.36, 0.00006, "reject"), ("P3", p3, 8.28, 0.61, "review")]:
        w, p = posterior(comp)
        print(label, round(w, 2), round(p, 5), decide(p),
              f"(book: W {book_w}, P {book_p}, {book_action})")
        assert abs(w - book_w) < 0.01 and decide(p) == book_action
        assert abs(p - book_p) < 0.005


if __name__ == "__main__":
    main()
