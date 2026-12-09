"""Top-k query completion with a trie that stores subtree maxima.

Chapter: Helping Users Formulate, Judge, and Explore
Section: Models of information seeking > Formulating the query > Data structures: tries,
top-k, and finite state transducers
Source: book/chapters/ch11-discovery-ux.adoc, listing at line 143

Inserts the book's five logged queries and asks for the top 3 completions of "co".
The book's result: cold start (340), cold-soak restart (120), coolant leak (90).
Counts are illustrative.

Run: .venv/bin/python examples/ch11-discovery-ux/trie_topk.py
"""
import heapq

class Node:
    __slots__ = ("children", "score", "best")
    def __init__(self):
        self.children = {}
        self.score = None      # score if a query ends here
        self.best = float("-inf")  # max score in this subtree

def insert(root, query, score):
    node = root
    node.best = max(node.best, score)
    for ch in query:
        node = node.children.setdefault(ch, Node())
        node.best = max(node.best, score)
    node.score = score

def top_k(root, prefix, k):
    node = root
    for ch in prefix:                      # walk to the prefix node
        node = node.children.get(ch)
        if node is None:
            return []
    out = []
    # heap of (-priority, tiebreak, text, node, is_terminal)
    heap = [(-node.best, 0, prefix, node, False)]
    counter = 1
    while heap and len(out) < k:
        neg, _, text, n, terminal = heapq.heappop(heap)
        if terminal:
            out.append((text, -neg))
            continue
        if n.score is not None:            # a query ends at this node
            heapq.heappush(heap, (-n.score, counter, text, n, True)); counter += 1
        for ch, child in n.children.items():
            heapq.heappush(heap, (-child.best, counter, text + ch, child, False)); counter += 1
    return out


def main():
    root = Node()
    for q, c in [("cold start", 340), ("cold-soak restart", 120), ("coolant leak", 90),
                 ("control board", 60), ("cold-soak test", 45)]:
        insert(root, q, c)
    result = top_k(root, "co", 3)
    for text, score in result:
        print(f"{score:>5}  {text}")
    assert result == [("cold start", 340), ("cold-soak restart", 120), ("coolant leak", 90)]
    print(top_k(root, "cold-", 5))


if __name__ == "__main__":
    main()
