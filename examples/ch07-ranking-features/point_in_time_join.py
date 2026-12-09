"""Chapter 7, Ranking at Scale and the Feature Lifecycle.
Section: The path of a query through ranking > The feature lifecycle > Point-in-time joins.
Source: book/chapters/ch07-ranking-features.adoc, listing at line 991.

Joins the book's training examples for "approved cold-soak fix A17" to the feature
log of ``is_current_approved`` for SB-113 as of each example's timestamp, and compares
with a naive join of today's ("latest") values. The book's table: 2026-02-05 08:12
rev B as-of 1 (naive 0, leak), rev C as-of 0 (naive 1, leak); 2026-02-15 16:40 rev C
as-of 1 (naive 1). Values are illustrative.

The listing uses pandas, which is not a companion dependency. With pandas installed
the book's function runs; without it, an equivalent pure-Python as-of join runs
instead so the example still shows the result.

Run: .venv/bin/python examples/ch07-ranking-features/point_in_time_join.py
"""
from datetime import datetime

try:
    import pandas as pd
except ImportError:  # optional dependency
    pd = None


def point_in_time_join(examples, feature_log, key="doc", ts="ts", valid="valid_from"):
    examples = examples.sort_values(ts)
    feature_log = feature_log.sort_values(valid)
    return pd.merge_asof(examples, feature_log, left_on=ts, right_on=valid,
                         by=key, direction="backward")   # latest value at or before ts


# ---------------------------------------------------------------- scaffolding
FEATURE_LOG = [  # doc, valid_from, is_current_approved
    ("rev B", "2025-06-02 09:00", 1),
    ("rev C", "2026-01-27 14:00", 0),   # draft
    ("rev C", "2026-02-10 09:00", 1),   # approved
    ("rev B", "2026-02-10 09:00", 0),   # superseded
]
EXAMPLES = [("2026-02-05 08:12", "rev B"), ("2026-02-05 08:12", "rev C"),
            ("2026-02-15 16:40", "rev C")]
BOOK = {("2026-02-05 08:12", "rev B"): (1, 0), ("2026-02-05 08:12", "rev C"): (0, 1),
        ("2026-02-15 16:40", "rev C"): (1, 1)}


def as_of_python(examples, feature_log):
    """The same semantics as merge_asof(direction="backward", by=doc)."""
    out = []
    for ts, doc in sorted(examples):
        rows = [r for r in feature_log if r[0] == doc and r[1] <= ts]
        out.append((ts, doc, max(rows, key=lambda r: r[1])[2] if rows else None))
    return out


def main():
    p = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M")
    if pd is not None:
        ex = pd.DataFrame([{"ts": p(t), "doc": d} for t, d in EXAMPLES])
        fl = pd.DataFrame([{"doc": d, "valid_from": p(v), "is_current_approved": x}
                           for d, v, x in FEATURE_LOG])
        joined = point_in_time_join(ex, fl)
        rows = [(r.ts.strftime("%Y-%m-%d %H:%M"), r.doc, int(r.is_current_approved))
                for r in joined.itertuples()]
        print("(pandas merge_asof)")
    else:
        rows = as_of_python(EXAMPLES, FEATURE_LOG)
        print("(pandas not installed: pure-Python as-of join with the same semantics)")
    latest = {}
    for d, v, x in sorted(FEATURE_LOG, key=lambda r: r[1]):
        latest[d] = x
    print(f"{'ts':<18} {'doc':<6} {'as-of':>5} {'naive':>5}")
    for ts, doc, asof in rows:
        naive = latest[doc]
        flag = "   <- leak" if asof != naive else ""
        print(f"{ts:<18} {doc:<6} {asof:>5} {naive:>5}{flag}")
        assert (asof, naive) == BOOK[(ts, doc)]


if __name__ == "__main__":
    main()
