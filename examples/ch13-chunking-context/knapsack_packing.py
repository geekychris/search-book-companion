"""Packing context under a token budget: 0/1 knapsack versus marginal greedy.

Chapter: Chunking and Reconstructing Context
Section: Four units that can differ > Packing context under a token budget > Packing as a
knapsack problem
Source: book/chapters/ch13-chunking-context.adoc, listing at line 418

Prints the knapsack optimum for the book's six candidates and budget 1,000
(book: "(25.0, ['A', 'B', 'C', 'E']) in insertion order"), greedy by value density
(book: B, A, F, value 24.5) and duplicate-aware greedy, where F given A is worth 0.5
(book: B, A, E, C, value 25.0). Values are illustrative.

Run: .venv/bin/python examples/ch13-chunking-context/knapsack_packing.py
"""


def knapsack(items, budget):
    """items: list of (id, tokens, value). Returns (best_value, chosen_ids)."""
    best = [0.0] * (budget + 1)
    choice = [[] for _ in range(budget + 1)]
    for item_id, w, v in items:
        for b in range(budget, w - 1, -1):       # iterate down: each item used once
            if best[b - w] + v > best[b]:
                best[b] = best[b - w] + v
                choice[b] = choice[b - w] + [item_id]
    b_star = max(range(budget + 1), key=lambda b: best[b])
    return best[b_star], choice[b_star]

items = [("A", 320, 9.0), ("B", 120, 7.0), ("C", 300, 4.0),
         ("D", 410, 6.0), ("E", 260, 5.0), ("F", 320, 8.5)]

def greedy_marginal(items, budget, marginal_value):
    chosen, used = [], 0
    remaining = list(items)
    while remaining:
        scored = [(marginal_value(i, chosen) / i[1], i) for i in remaining if used + i[1] <= budget]
        if not scored:
            break
        density, best_item = max(scored)
        if density <= 0:
            break
        chosen.append(best_item); used += best_item[1]
        remaining.remove(best_item)
    return chosen


def main():
    result = knapsack(items, 1000)
    print(result)   # (25.0, ['A', 'B', 'C', 'E']) in insertion order
    assert result == (25.0, ["A", "B", "C", "E"])

    plain = greedy_marginal(items, 1000, lambda i, chosen: i[2])
    print("greedy by density:", [i[0] for i in plain], sum(i[2] for i in plain))
    assert [i[0] for i in plain] == ["B", "A", "F"] and sum(i[2] for i in plain) == 24.5

    def redundancy_aware(item, chosen):
        if item[0] == "F" and any(c[0] == "A" for c in chosen):
            return 0.5                            # F is a mirrored copy of A
        if item[0] == "A" and any(c[0] == "F" for c in chosen):
            return 0.5
        return item[2]
    aware = greedy_marginal(items, 1000, redundancy_aware)
    value = sum(redundancy_aware(i, aware[:k]) for k, i in enumerate(aware))
    print("duplicate-aware greedy:", [i[0] for i in aware], value)
    assert [i[0] for i in aware] == ["B", "A", "E", "C"] and value == 25.0


if __name__ == "__main__":
    main()
