"""Privacy thresholds and ACL filtering for query suggestions.

Chapter: Helping Users Formulate, Judge, and Explore
Section: Models of information seeking > Formulating the query > Privacy thresholds for
suggestions
Source: book/chapters/ch11-discovery-ux.adoc, listing at line 218

Applies the k-distinct-users rule (k = 5, 30-day window) to a synthetic query log and
shows the book's point: a query one engineer repeats ("A17-004 seal Müller pricing
dispute") never becomes a suggestion. Then filters document-derived suggestions by the
ACL groups of their source records in corpus/a17, so an engineer without
contracts-readers never sees a completion built from a restricted contract title.
The log is synthetic (seed 7); records are illustrative.

Run: .venv/bin/python examples/ch11-discovery-ux/suggestion_privacy.py
"""
import json
import random
from dataclasses import dataclass
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def eligible_log_suggestions(log_rows, k_users=5, window_days=30, now=None):
    """log_rows: iterable of (normalized_query, user_id, day)."""
    users_by_query = {}
    for q, user, day in log_rows:
        if now - day <= window_days:
            users_by_query.setdefault(q, set()).add(user)
    # keep a query only if enough distinct people issued it
    return {q: len(u) for q, u in users_by_query.items() if len(u) >= k_users}

def visible_doc_suggestions(candidates, user_groups):
    # candidates carry the ACL groups of the record they came from
    return [c for c in candidates if c.acl_groups & user_groups or c.public]


@dataclass
class Candidate:
    text: str
    acl_groups: set
    public: bool = False


def main():
    rng = random.Random(7)
    log = []
    for _ in range(60):
        log.append(("cold-soak restart", f"u-{rng.randint(1, 40)}", rng.randint(70, 100)))
    for _ in range(12):
        log.append(("a17-004 seal", f"u-{rng.randint(1, 40)}", rng.randint(70, 100)))
    log += [("a17-004 seal müller pricing dispute", "u-417", d) for d in range(80, 100)]
    log += [("relay icing a17", f"u-{u}", 40) for u in range(1, 9)]   # outside the window

    eligible = eligible_log_suggestions(log, now=100)
    for q, n in sorted(eligible.items()):
        print(f"eligible: {q!r} ({n} distinct users)")
    assert "a17-004 seal müller pricing dispute" not in eligible
    assert "relay icing a17" not in eligible and "cold-soak restart" in eligible

    records = [json.loads(l) for l in CORPUS.open(encoding="utf-8")]
    cands = [Candidate(t, set(r["acl"]["groups"]))
             for r in records for t in r["title"].values() if t.lower().startswith(("supply", "a17-004"))]
    engineer = {"eng-all", "eng-thermal", "eng-a17"}
    shown = visible_doc_suggestions(cands, engineer)
    print(f"document-derived candidates: {len(cands)}; visible to u-417: {len(shown)}")
    for c in shown:
        print("  ", c.text)
    assert not any("contract" in c.text.lower() for c in shown)
    assert len(visible_doc_suggestions(cands, engineer | {"contracts-readers"})) == len(cands)


if __name__ == "__main__":
    main()
