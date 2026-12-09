"""Reference engine: analyzer, positional index, BM25 explanation, exact cosine, CLI."""
import math
import subprocess
import sys

import numpy as np
import pytest

from sdabook import BM25, ExactCosine, PositionalIndex, analyze, embed, load_records
from sdabook.bm25 import idf
from sdabook.cli import main


@pytest.fixture(scope="module")
def records():
    return load_records()


@pytest.fixture(scope="module")
def index(records):
    return PositionalIndex.from_records(records)


def toks(text, lang="en"):
    return [(t.term, t.position, t.start, t.end) for t in analyze(text, lang)]


def test_identifiers_kept_whole_and_hyphens_split():
    t = toks("Cold-soak restart failed on assembly A17 after SB-113")
    assert ("cold", 0, 0, 4) in t and ("soak", 1, 5, 9) in t
    assert ("sb-113", 8, 47, 53) in t
    assert [x[0] for x in toks("A17‑004")] == ["a17-004"]  # non-breaking hyphen


def test_stopwords_leave_gaps():
    t = toks("Why do A17 units fail in the cold?")
    assert [(x[0], x[1]) for x in t] == [("a17", 2), ("unit", 3), ("fail", 4), ("cold", 7)]


def test_french_elision_matches_book_offsets():
    text = "Redémarrage de l’assemblage A17 : joints et roulements"
    t = toks(text, "fr")
    assert ("assemblage", 2, 15, 27) in t
    assert ("a17", 3, 28, 31) in t


def test_german_decompounding_matches_book():
    text = "Kaltstartheizung der Lagerdichtung A17‑004 für Müller"
    t = analyze(text, "de")
    at0 = [x.term for x in t if x.position == 0]
    assert at0 == ["kaltstartheizung", "kalt", "start", "heizung"]
    assert all((x.start, x.end) == (0, 16) for x in t if x.position == 0)
    assert ("lagerdichtung", 2, 21, 34) in [(x.term, x.position, x.start, x.end) for x in t]


def test_postings_sorted_and_positional(index):
    for field, terms in index.postings.items():
        for term, plist in terms.items():
            docs = [p.doc for p in plist]
            assert docs == sorted(docs) and len(set(docs)) == len(docs)
            for p in plist:
                assert p.positions == sorted(p.positions)
    assert index.phrase("text_en", ["cold", "soak"])
    dump = index.dump_postings("kaltstartheizung")
    assert "IR-2296@1" in dump and "SB-113@C-de" in dump


def test_bm25_explanation_sums_to_score(index):
    bm25 = BM25(index)
    hits = bm25.search("Why do A17 units fail in the cold?")
    assert hits[0].key == "IR-2291@1"
    for h in hits:
        assert math.isclose(h.score, sum(t.score for t in h.terms), rel_tol=1e-9)
        for t in h.terms:
            assert math.isclose(t.idf, idf(t.n, t.df))
    assert "idf" in bm25.explain(hits[0])


def test_acl_early_binding_hides_contracts(index):
    bm25 = BM25(index)
    default = {h.key for h in bm25.search("Kaltwerk supply contract", k=50)}
    assert not any(k.startswith("C-") for k in default)
    reader = {h.key for h in bm25.search("Kaltwerk supply contract", k=50, groups=["contracts-readers"])}
    assert {"C-2291@1", "C-2294@1", "C-2307@1"} <= reader


def test_current_only_drops_superseded(index):
    bm25 = BM25(index)
    keys = {h.key for h in bm25.search("SB-113", k=50, current_only=True, as_of="2026-12-01")}
    assert "SB-113@C" in keys and "SB-113@B" not in keys


def test_multilingual_queries(index):
    bm25 = BM25(index)
    assert bm25.search("Heizung")[0].key in {"IR-2296@1", "SB-113@C-de"}
    assert {h.key for h in bm25.search("assemblage")} >= {"IR-2313@1", "MAN-A17-fr@7"}


def test_exact_cosine_is_exact(records):
    scorer = ExactCosine.from_records(records)
    q = embed("check valve A17 coolant return")
    top = scorer.search(q, k=len(records))
    brute = sorted(((float(v @ q / np.linalg.norm(q)), k) for k, v in zip(scorer.keys, scorer.vectors)),
                   key=lambda x: (-x[0], x[1]))
    assert [k for k, _ in top] == [k for _, k in brute]
    assert top[0][0] == "CAT-A17-022@1"


def test_cli_subcommands(capsys):
    assert main(["analyze", "--lang", "fr", "l’assemblage A17"]) == 0
    assert "assemblage" in capsys.readouterr().out
    assert main(["search", "A17-004 seal", "--explain", "-k", "3"]) == 0
    out = capsys.readouterr().out
    assert "sum of:" in out and "idf" in out
    assert main(["dump-postings", "A17-004"]) == 0
    assert "ids:a17-004" in capsys.readouterr().out


def test_console_script_installed():
    exe = __import__("shutil").which("sdabook") or str(__import__("pathlib").Path(sys.executable).with_name("sdabook"))
    out = subprocess.run([exe, "search", "cold soak restart", "-k", "2"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and "IR-" in out.stdout


def test_nested_group_expansion(index):
    from sdabook.bm25 import expand_groups
    assert expand_groups(["eng-a17"]) == {"eng-a17", "eng-thermal", "eng-all"}
    keys = {h.key for h in BM25(index).search("non-return valve inspection", groups=["eng-a17"])}
    assert "MAN-A17@7" in keys  # MAN-A17 is restricted to eng-thermal
