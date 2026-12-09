"""A positional inverted index with explicit postings.

Fields: ``text_en``, ``text_de``, ``text_fr`` (title and body of that language, each
analyzed with its own analyzer) and ``ids`` (keyword field: canonical id, revision id,
components and assemblies, lower-cased, one value per position).

Each posting is ``(doc, positions, offsets)``; documents are numbered in the order
they are added, so every posting list is sorted for free (chapter 4).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .analysis import analyze
from .corpus import languages, record_text

TEXT_LANGS = ("en", "de", "fr")


@dataclass
class Posting:
    doc: int
    positions: list[int] = field(default_factory=list)
    offsets: list[tuple[int, int]] = field(default_factory=list)

    @property
    def tf(self) -> int:
        return len(self.positions)


class PositionalIndex:
    def __init__(self) -> None:
        self.postings: dict[str, dict[str, list[Posting]]] = defaultdict(dict)
        self.lengths: dict[str, dict[int, int]] = defaultdict(dict)
        self.docs: list[dict] = []

    # ------------------------------------------------------------------ build
    def add(self, record: dict) -> int:
        doc = len(self.docs)
        self.docs.append(record)
        for lang in languages(record):
            if lang not in TEXT_LANGS:
                continue
            text = record_text(record, lang)
            self._add_tokens(f"text_{lang}", doc, analyze(text, lang))
        ids = [record["canonical_id"], record["revision_id"], *record.get("components", []),
               *record.get("assemblies", [])]
        per_term: dict[str, Posting] = {}
        for pos, value in enumerate(dict.fromkeys(v.lower() for v in ids)):
            per_term.setdefault(value, Posting(doc)).positions.append(pos)
            per_term[value].offsets.append((0, 0))
        for term, p in per_term.items():
            self.postings["ids"].setdefault(term, []).append(p)
        self.lengths["ids"][doc] = len(per_term)
        return doc

    def _add_tokens(self, field_name: str, doc: int, tokens) -> None:
        per_term: dict[str, Posting] = {}
        for t in tokens:
            p = per_term.setdefault(t.term, Posting(doc))
            p.positions.append(t.position)
            p.offsets.append((t.start, t.end))
        for term, p in per_term.items():
            self.postings[field_name].setdefault(term, []).append(p)
        # Field length counts tokens that occupy a new position (subwords do not).
        self.lengths[field_name][doc] = len({t.position for t in tokens})

    @classmethod
    def from_records(cls, records: list[dict]) -> "PositionalIndex":
        idx = cls()
        for r in records:
            idx.add(r)
        return idx

    # ------------------------------------------------------------------ read
    @property
    def fields(self) -> list[str]:
        return sorted(self.postings)

    def postings_for(self, field_name: str, term: str) -> list[Posting]:
        return self.postings.get(field_name, {}).get(term, [])

    def doc_count(self, field_name: str) -> int:
        return len(self.lengths.get(field_name, {}))

    def avg_length(self, field_name: str) -> float:
        lens = self.lengths.get(field_name, {})
        return sum(lens.values()) / len(lens) if lens else 0.0

    def doc_key(self, doc: int) -> str:
        return self.docs[doc]["revision_id"]

    def phrase(self, field_name: str, terms: list[str], slop: int = 0) -> list[int]:
        """Documents where ``terms`` occur in order, each within ``slop`` extra positions."""
        lists = [{p.doc: p.positions for p in self.postings_for(field_name, t)} for t in terms]
        if not lists:
            return []
        hits = []
        for doc in sorted(set.intersection(*(set(l) for l in lists))):
            for start in lists[0][doc]:
                prev, ok = start, True
                for l in lists[1:]:
                    nxt = [p for p in l[doc] if prev < p <= prev + 1 + slop]
                    if not nxt:
                        ok = False
                        break
                    prev = nxt[0]
                if ok:
                    hits.append(doc)
                    break
        return hits

    def dump_postings(self, term: str, field_name: str | None = None) -> str:
        """Human-readable postings for ``term`` in one field or every field."""
        term = term.lower()
        fields = [field_name] if field_name else self.fields
        lines = []
        for f in fields:
            plist = self.postings_for(f, term)
            if not plist:
                continue
            lines.append(f"{f}:{term}  df={len(plist)}  (N={self.doc_count(f)})")
            for p in plist:
                offs = " ".join(f"{s}-{e}" for s, e in p.offsets)
                lines.append(f"  doc {p.doc:>3} {self.doc_key(p.doc):<28} tf={p.tf} "
                             f"positions={p.positions} offsets=[{offs}]")
        return "\n".join(lines) if lines else f"no postings for {term!r}"
