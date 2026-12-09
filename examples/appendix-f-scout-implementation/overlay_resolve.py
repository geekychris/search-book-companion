"""Appendix F: Scout Labs Implementation Notes
Section: The read path as code
Source: book/chapters/appendix-f-scout-implementation.adoc, listing at line 83

Resolves entity-level sentiment for post P through the user, team and company overlays
before the global machine value, then builds and merges an exact (week, sentiment)
chart over two shards. Book: after the analyst's override (E3), resolve("P", "Apple
support") is negative for a reader at company C and neutral at company D, and
resolve("P", "iPhone") is positive for both. Posts and values are illustrative.

Run: .venv/bin/python examples/appendix-f-scout-implementation/overlay_resolve.py
"""
from collections import Counter

ORDER = ("user", "team", "company")          # sparse overlays, checked before global

def resolve(key, entity, scopes, overlays, global_value):
    """Effective value for (document key, entity) under a reader's scopes.

    scopes:   {"user": "u17", "team": "t3", "company": "C"}
    overlays: {("company", "C"): {(key, entity): value}, ...}  sparse hash maps
    global_value(key, entity) -> machine value, or None if not computed yet
    """
    for level in ORDER:
        table = overlays.get((level, scopes[level]))
        if table is not None:
            v = table.get((key, entity))
            if v is not None:
                return v
    return global_value(key, entity)

def chart(matches, entity, scopes, overlays, global_value, week_of):
    """Exact (week, sentiment) counts over every match on one shard."""
    buckets = Counter()
    for key in matches:
        s = resolve(key, entity, scopes, overlays, global_value)
        buckets[week_of(key), s if s is not None else "unknown"] += 1
    return buckets

def merge(shard_buckets):
    """Coordinator: exact merge by bucket key of complete shard contributions."""
    total = Counter()
    for b in shard_buckets:
        total.update(b)
    return total


# --- scaffolding -------------------------------------------------------------------------
GLOBAL = {("P", "iPhone"): "positive", ("P", "Apple support"): "neutral",   # E2, dictionary v1
          ("Q", "Apple support"): "negative", ("R", "iPhone"): "positive"}
OVERLAYS = {("company", "C"): {("P", "Apple support"): "negative"}}         # E3, analyst at C
WEEK = {"P": "W", "Q": "W", "R": "W+1", "S": "W+1"}                          # S: not enriched yet


def global_value(key, entity):
    return GLOBAL.get((key, entity))


def main():
    reader_c = {"user": "u17", "team": "t3", "company": "C"}
    reader_d = {"user": "u40", "team": "t9", "company": "D"}
    rc = resolve("P", "Apple support", reader_c, OVERLAYS, global_value)
    rd = resolve("P", "Apple support", reader_d, OVERLAYS, global_value)
    ic = resolve("P", "iPhone", reader_c, OVERLAYS, global_value)
    id_ = resolve("P", "iPhone", reader_d, OVERLAYS, global_value)
    print(f"Apple support: company C -> {rc}, company D -> {rd}")
    print(f"iPhone:        company C -> {ic}, company D -> {id_}")
    assert (rc, rd, ic, id_) == ("negative", "neutral", "positive", "positive")

    shard1, shard2 = ["P", "R"], ["Q", "S"]                 # matches on each shard
    per_shard = [chart(m, "Apple support", reader_c, OVERLAYS, global_value, WEEK.get)
                 for m in (shard1, shard2)]
    total = merge(per_shard)
    print("chart for company C, Apple support:")
    for (week, s), n in sorted(total.items()):
        print(f"  {week:<4} {s:<9} {n}")
    assert total == {("W", "negative"): 2, ("W+1", "unknown"): 2}


if __name__ == "__main__":
    main()
