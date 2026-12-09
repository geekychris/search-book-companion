"""The A17 corpus, queries and judgments are well formed and contain the book's failure cases."""
import hashlib
import json

from sdabook.corpus import load_qrels, load_queries, load_records

REQUIRED = ["source_id", "canonical_id", "revision_id", "type", "status", "supersedes",
            "valid_from", "valid_to", "assemblies", "components", "title", "body", "acl",
            "checksum", "fetched_at", "parser_version", "enricher_version"]


def by_rev():
    return {r["revision_id"]: r for r in load_records()}


def test_record_shape_and_checksums():
    recs = load_records()
    assert 30 <= len(recs) <= 60
    assert len({r["revision_id"] for r in recs}) == len(recs)
    for r in recs:
        for k in REQUIRED:
            assert k in r, (r["revision_id"], k)
        assert r["illustrative"] is True
        assert "en" in r["title"] or "de" in r["title"] or "fr" in r["title"]
        content = json.dumps({"title": r["title"], "body": r["body"]}, sort_keys=True, ensure_ascii=False)
        assert r["checksum"] == "sha256:" + hashlib.sha256(content.encode()).hexdigest()


def test_supersession_and_zero_clicks():
    d = by_rev()
    b, c = d["SB-113@B"], d["SB-113@C"]
    assert b["status"] == "superseded" and b["valid_to"] == c["valid_from"] == "2026-02-10"
    assert c["status"] == "approved" and c["supersedes"] == ["SB-113@B"]
    assert c["clicks_90d"] == 0 and b["clicks_90d"] > 0
    text = (c["title"]["en"] + " " + c["body"]["en"]).lower()
    assert "cold" not in text and "fail" not in text


def test_failure_cases_present():
    d = by_rev()
    assert "Kaltstartfehler" in d["IR-2296@1"]["body"]["de"]
    assert "l’assemblage" in d["IR-2313@1"]["title"]["fr"]
    assert d["SB-113@C-de"]["duplicate_of"] == "SB-113@C"
    assert d["C-2291@1"]["acl"]["groups"] == ["contracts-readers"]
    assert set(d["IR-2305@1"]["conflicts_with"]) == {"IR-2310"}
    assert d["OV-PRICE-A17-004@2026-03-02"]["price"]["amount_minor"] == 8450
    assert d["SN-2214@1"]["prices"][0]["amount_minor"] == 9120


def test_queries_and_qrels_consistent():
    revs = set(by_rev())
    qids = {q["id"] for q in load_queries()}
    qrels = load_qrels()
    assert set(qrels) <= qids
    for q, judged in qrels.items():
        for doc, grade in judged.items():
            assert doc in revs
            assert 0 <= grade <= 4
