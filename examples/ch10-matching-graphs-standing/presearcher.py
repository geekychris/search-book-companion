"""Reverse search: a term-extracting presearcher for stored rules.

Chapter: Matching, Graphs, and Standing Queries
Section: Search without a search box > Reverse search: indexing the queries > Term
extraction: what each rule must contain
Source: book/chapters/ch10-matching-graphs-standing.adoc, listing at line 648

Registers the book's five rules R1-R5, prints the extracted terms per rule, then matches
the enriched supplier notice. The book says: five candidates out of five rules, and four
alerts (R1-R4; R5 fails). Document frequencies for rarity come from corpus/a17 (plus
illustrative counts for terms the corpus lacks). Rules and the notice are illustrative.

Run: .venv/bin/python examples/ch10-matching-graphs-standing/presearcher.py
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


class Presearcher:
    def __init__(self, df):
        self.df = df                        # term -> document frequency, for rarity
        self.index = defaultdict(set)       # term -> rule ids
        self.always = set()
        self.rules = {}

    def extract(self, node):
        """node: ('term', t) | ('and', [..]) | ('or', [..]) | ('not', x) | ('range', ...).
        Returns a set of terms, one of which every matching document must contain, or None."""
        kind = node[0]
        if kind == "term":
            return {node[1]}
        if kind == "and":
            options = [s for s in (self.extract(c) for c in node[1]) if s]
            if not options:
                return None
            return min(options, key=lambda s: sum(self.df.get(t, 0) for t in s))
        if kind == "or":
            parts = [self.extract(c) for c in node[1]]
            if any(p is None for p in parts):
                return None                 # some branch cannot be indexed
            return set().union(*parts)
        return None                         # not, range, wildcard

    def register(self, rule_id, tree, verify):
        self.rules[rule_id] = verify
        terms = self.extract(tree)
        if terms is None:
            self.always.add(rule_id)
        else:
            for t in terms:
                self.index[t].add(rule_id)

    def match(self, doc_terms, doc):
        candidates = set(self.always)
        for t in doc_terms:
            candidates |= self.index.get(t, set())
        return sorted(r for r in candidates if self.rules[r](doc)), len(candidates)


def corpus_df():
    df = Counter()
    for line in CORPUS.open(encoding="utf-8"):
        r = json.loads(line)
        text = " ".join(list(r["title"].values()) + list(r["body"].values())).lower()
        df.update(set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text)))
    # Terms absent from the small corpus get illustrative frequencies.
    df.update({"nordwerk": 3, "recall": 40, "freeze": 12, "thermostat": 1})
    return df


def main():
    ps = Presearcher(corpus_df())
    T = lambda t: ("term", t)
    rules = {
        "R1": (("and", [T("a17-004"), ("or", [T("cold"), T("freeze"), ("and", [T("cold"), T("soak")])])]),
               lambda d: "a17-004" in d["terms"] and bool({"cold", "freeze"} & d["terms"])),
        "R2": (("and", [T("nordwerk"), T("recall")]),
               lambda d: {"nordwerk", "recall"} <= d["terms"]),
        "R3": (("and", [T("a17"), ("not", ("term", "status:draft"))]),
               lambda d: "a17" in d["terms"] and d["status"] != "draft"),
        "R4": (("or", [T("heater"), T("thermostat")]),
               lambda d: bool({"heater", "thermostat"} & d["terms"])),
        "R5": (("range", "price_delta", ">", 0.10),
               lambda d: d.get("price_delta", 0) > 0.10),
    }
    book_extracted = {"R1": {"a17-004"}, "R2": {"nordwerk"}, "R3": {"a17"},
                      "R4": {"heater", "thermostat"}, "R5": None}
    for rid, (tree, verify) in rules.items():
        ps.register(rid, tree, verify)
        extracted = ps.extract(tree)
        print(f"{rid}: extracted {sorted(extracted) if extracted else 'none: always-candidate'}")
        assert extracted == book_extracted[rid]

    notice_terms = {"nordwerke", "nordwerk", "seal", "batch", "recall", "a17-004", "a17",
                    "heater", "cold"}
    doc = {"terms": notice_terms, "status": "issued"}
    matched, n_candidates = ps.match(notice_terms, doc)
    print(f"candidates: {n_candidates} of {len(rules)}; matched: {matched}")
    assert n_candidates == 5 and matched == ["R1", "R2", "R3", "R4"]


if __name__ == "__main__":
    main()
