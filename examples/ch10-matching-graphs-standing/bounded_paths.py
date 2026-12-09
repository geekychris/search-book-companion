"""Bounded path traversal with per-hop limits, a total budget and provenance.

Chapter: Matching, Graphs, and Standing Queries
Section: Search without a search box > Graph storage, navigation, graph ANN, and graph
features > Navigation in the A17 corpus
Source: book/chapters/ch10-matching-graphs-standing.adoc, listing at line 559

Builds the small A17 graph from the book's figure (supplier -> supplies -> part ->
component_of -> assembly -> installed_in -> fleet), answers the notice-routing path
query with provenance, joins the current (non-superseded) bulletin that applies to the
part from corpus/a17/records.ndjson, and then shows truncation with a tight per-hop
limit. The graph and fleets are illustrative; the book states no output for this listing.

Run: .venv/bin/python examples/ch10-matching-graphs-standing/bounded_paths.py
"""
import json
from collections import defaultdict, deque
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def bounded_paths(start, steps, edges, per_hop_limit=1000, total_budget=20000):
    """steps: list of edge types to follow in order, e.g. ["supplies", "component_of", "installed_in"].
    edges(node, etype) -> iterable of (target, source_record_id). Returns (paths, truncated)."""
    frontier = deque([(start, [])])
    truncated, visited = False, 0
    for etype in steps:
        nxt = deque()
        for node, path in frontier:
            for i, (target, rec) in enumerate(edges(node, etype)):
                if i >= per_hop_limit or visited >= total_budget:
                    truncated = True
                    break
                visited += 1
                nxt.append((target, path + [(node, etype, target, rec)]))
        frontier = nxt
    return list(frontier), truncated


def main():
    records = [json.loads(l) for l in CORPUS.open(encoding="utf-8")]
    graph = defaultdict(list)            # (node, etype) -> [(target, source_record_id)]
    # Edges from the book's figure; provenance names an (illustrative) source record.
    graph[("Nordwerk GmbH", "supplies")] += [("A17-004", "SN-077@1")]
    graph[("A17-004", "component_of")] += [("A17", "A17-004@1")]
    graph[("A17", "installed_in")] += [("fleet North-3", "fleet-register@2026-11"),
                                       ("fleet North-7", "fleet-register@2026-11")]
    # "applies to" edges come from bulletin records in the corpus.
    applies = defaultdict(list)
    for r in records:
        if r["type"] == "bulletin":
            for part in r["components"]:
                applies[part].append(r)

    edges = lambda node, etype: graph.get((node, etype), [])
    steps = ["supplies", "component_of", "installed_in"]
    paths, truncated = bounded_paths("Nordwerk GmbH", steps, edges)
    print(f"{len(paths)} paths, truncated={truncated}")
    for unit, path in paths:
        part = path[0][2]
        current = [b["revision_id"] for b in applies[part]
                   if b["status"] == "approved" and not b.get("valid_to")]
        print(f"  {unit}: current bulletins for {part}: {current}")
        for node, etype, target, rec in path:
            print(f"      {node} -{etype}-> {target}   [from {rec}]")
    assert len(paths) == 2 and not truncated

    paths, truncated = bounded_paths("Nordwerk GmbH", steps, edges, per_hop_limit=1)
    print(f"per_hop_limit=1: {len(paths)} path(s), truncated={truncated}")
    assert len(paths) == 1 and truncated


if __name__ == "__main__":
    main()
