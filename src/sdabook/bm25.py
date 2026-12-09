"""BM25 over the positional index, with a per-term explanation.

score(d, Q) = sum over fields f and query terms t of
    idf(t, f) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avgdl))
with Lucene's idf(t) = ln(1 + (N - df + 0.5) / (df + 0.5)), k1 = 1.2, b = 0.75 (chapter 4).
Field scores are summed ("most fields").
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from .analysis import analyze
from .index import PositionalIndex, TEXT_LANGS

DEFAULT_GROUPS = ("eng-all", "eng-thermal", "eng-a17")
NOT_CURRENT = {"superseded", "withdrawn", "quarantined"}
# Nested groups from chapter 8: eng-a17 is in eng-thermal, which is in eng-all.
GROUP_PARENTS = {"eng-a17": "eng-thermal", "eng-thermal": "eng-all"}


def expand_groups(groups) -> set[str]:
    """Principal expansion: a member of a group is also a member of its ancestors."""
    out = set()
    for g in groups:
        while g and g not in out:
            out.add(g)
            g = GROUP_PARENTS.get(g)
    return out


@dataclass
class TermScore:
    field: str
    term: str
    tf: int
    df: int
    n: int
    idf: float
    dl: int
    avgdl: float
    score: float

    def explain(self, k1: float, b: float) -> str:
        return (f"{self.field}:{self.term:<14} {self.score:7.4f} = idf {self.idf:.4f} "
                f"[ln(1 + ({self.n} - {self.df} + 0.5) / ({self.df} + 0.5))] x tf-norm "
                f"[{self.tf} x {k1 + 1:.1f} / ({self.tf} + {k1} x (1 - {b} + {b} x "
                f"{self.dl} / {self.avgdl:.2f}))]")


@dataclass
class Hit:
    doc: int
    key: str
    score: float
    terms: list[TermScore] = field(default_factory=list)


def idf(n: int, df: int) -> float:
    return math.log(1 + (n - df + 0.5) / (df + 0.5))


def query_terms(query: str, field_name: str) -> list[str]:
    if field_name == "ids":
        return list(dict.fromkeys(t.term for t in analyze(query, "en") if t.type in ("<ID>", "<NUM>")))
    lang = field_name.split("_", 1)[1]
    return list(dict.fromkeys(t.term for t in analyze(query, lang)))


def visible(record: dict, groups, as_of: str | None, current_only: bool) -> bool:
    if groups is not None and not set(record["acl"]["groups"]) & expand_groups(groups):
        return False
    if current_only:
        if record["status"] in NOT_CURRENT:
            return False
        if record.get("valid_to") and as_of and record["valid_to"] <= as_of:
            return False
    return True


class BM25:
    def __init__(self, index: PositionalIndex, k1: float = 1.2, b: float = 0.75):
        self.index, self.k1, self.b = index, k1, b

    def term_score(self, field_name: str, term: str, doc: int, tf: int) -> TermScore:
        idx = self.index
        n = idx.doc_count(field_name)
        df = len(idx.postings_for(field_name, term))
        dl = idx.lengths[field_name][doc]
        avgdl = idx.avg_length(field_name)
        w = idf(n, df)
        s = w * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * dl / avgdl))
        return TermScore(field_name, term, tf, df, n, w, dl, avgdl, s)

    def search(self, query: str, k: int = 10, *, groups=DEFAULT_GROUPS, as_of: str | None = None,
               current_only: bool = False) -> list[Hit]:
        as_of = as_of or date.today().isoformat()
        hits: dict[int, Hit] = {}
        for field_name in [f"text_{l}" for l in TEXT_LANGS] + ["ids"]:
            for term in query_terms(query, field_name):
                for p in self.index.postings_for(field_name, term):
                    rec = self.index.docs[p.doc]
                    if not visible(rec, groups, as_of, current_only):
                        continue
                    ts = self.term_score(field_name, term, p.doc, p.tf)
                    h = hits.setdefault(p.doc, Hit(p.doc, self.index.doc_key(p.doc), 0.0))
                    h.terms.append(ts)
                    h.score += ts.score
        ranked = sorted(hits.values(), key=lambda h: (-h.score, h.key))
        return ranked[:k]

    def explain(self, hit: Hit) -> str:
        lines = [f"{hit.score:.4f}  sum of:"]
        for ts in sorted(hit.terms, key=lambda t: -t.score):
            lines.append("  " + ts.explain(self.k1, self.b))
        return "\n".join(lines)
