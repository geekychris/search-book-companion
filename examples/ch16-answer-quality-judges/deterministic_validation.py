"""Deterministic answer validation: citations resolve, identifiers are grounded,
revisions exist, and a revision stated as current is approved and not superseded.

Chapter: Answer Quality and Human Versus AI Judges
Section: Separate retrieval, assembly, and answer measures > Deterministic validation first
Source: book/chapters/ch16-answer-quality-judges.adoc, listing at line 83

Builds the revision table and the context passages from corpus/a17, validates a
four-sentence answer that contains one good sentence and one instance of each failure
(superseded revision stated as current, invented bulletin SB-131, citation to a passage
that was not in the context, ungrounded identifier), and prints the issues. The answer
is illustrative; no model or judge is called.

Run: .venv/bin/python examples/ch16-answer-quality-judges/deterministic_validation.py
"""
import json
import re
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"

ID_RE = re.compile(r"\b(?:A\d{2}-\d{3}|SB-\d{3})\b")
REV_RE = re.compile(r"\bSB-(\d{3})\s*(?:rev(?:ision)?\.?\s*)([A-Z])\b", re.I)

def validate(answer_sentences, context, revision_table, today):
    """answer_sentences: list of (text, [handles]); context: handle -> passage dict."""
    issues = []
    for i, (text, handles) in enumerate(answer_sentences):
        cited = [context.get(h) for h in handles]
        if None in cited:
            issues.append((i, "citation does not resolve to provided context"))
            continue
        cited_text = " ".join(p["text"] for p in cited)
        for ident in ID_RE.findall(text):
            if ident not in cited_text:
                issues.append((i, f"{ident} not grounded in cited spans"))
        for num, rev in REV_RE.findall(text):
            rec = revision_table.get((f"SB-{num}", rev.upper()))
            if rec is None:
                issues.append((i, f"SB-{num} rev {rev} does not exist"))
            elif "current" in text.lower() and (rec["status"] != "approved"
                                                or rec.get("superseded_on", "9999") <= today):
                issues.append((i, f"SB-{num} rev {rev} stated current but is {rec['status']}"))
    return issues


def main():
    records = [json.loads(l) for l in CORPUS.open(encoding="utf-8")]
    revision_table = {}
    for r in records:
        if r["type"] == "bulletin":
            canon, rev = r["revision_id"].split("@")
            if len(rev) == 1:                       # skip translations such as "C-de"
                entry = {"status": r["status"]}
                if r["valid_to"]:
                    entry["superseded_on"] = r["valid_to"]
                revision_table[(canon, rev)] = entry
    by_id = {r["revision_id"]: r for r in records}
    context = {f"[{i}]": {"id": rid, "text": by_id[rid]["body"]["en"]}
               for i, rid in enumerate(["IR-2291@1", "SB-113@C", "SB-113@B"], 1)}

    answer = [
        ("A17 units fail to restart because the start inhibit trips before the A17-004 "
         "heater reaches preload.", ["[1]"]),
        ("The current fix is SB-113 rev B, which replaces the A17-004 seal.", ["[3]"]),
        ("SB-131 rev A adds a relay heater to A17-009.", ["[2]"]),
        ("Seal leakage was confirmed at three sites.", ["[4]"]),
    ]
    issues = validate(answer, context, revision_table, today="2026-12-01")
    for i, msg in issues:
        print(f"sentence {i}: {msg}")
    assert issues == [
        (1, "SB-113 rev B stated current but is superseded"),
        (2, "SB-131 not grounded in cited spans"),
        (2, "A17-009 not grounded in cited spans"),
        (2, "SB-131 rev A does not exist"),
        (3, "citation does not resolve to provided context"),
    ]
    good = [("The current fix is SB-113 rev C.", ["[2]"])]
    print("rev C as current:", validate(good, context, revision_table, "2026-12-01") or "no issues")
    assert validate(good, context, revision_table, "2026-12-01") == []


if __name__ == "__main__":
    main()
