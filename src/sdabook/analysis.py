"""A transparent analyzer: every token keeps its term, position, position length,
source offsets and type, so you can see exactly what the index will contain.

It follows the behaviour described in chapter 2 of the book, in miniature:

* identifiers that mix letters, digits and hyphens (A17-004, SB-113, MH-4471-B) are
  kept whole, with non-breaking and other Unicode hyphens normalized to "-";
* ordinary hyphenated words are split ("cold-soak" -> "cold", "soak");
* French elision is removed ("l’assemblage" -> "assemblage") while the offsets still
  cover the elided form;
* German compounds are split with a small dictionary decompounder; the parts are
  emitted at the compound's position (increment 0) with the compound's offsets;
* stop words are removed but leave a gap in the positions;
* a light stemmer (plural "s" for English, plural "s"/"x" for French) and diacritic
  folding for German and French.

This is a teaching analyzer, not a replacement for Lucene's language analyzers.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, asdict

HYPHENS = "-‐‑‒–­"
APOSTROPHES = "'’"

_TOKEN_RE = re.compile(
    rf"[^\W_]+(?:[{HYPHENS}{APOSTROPHES}.][^\W_]+)*", re.UNICODE
)

STOPWORDS = {
    "en": set("""a an and are as at be but by do does for from has have if in into is it its
        of on or so such that the their then there these they this to was were when where
        which while who why will with we our after before""".split()),
    "de": set("""der die das den dem des ein eine einer eines einem einen und oder bei für
        fur nach von vom zu zur zum im in ist sind mit auf über uber nicht bis""".split()),
    "fr": set("""le la les l un une des de du d et ou en à a au aux sur pour par dans est
        sont ce cette qui que qu ne n se s après apres""".split()),
}

FRENCH_ELISIONS = {"l", "d", "j", "m", "n", "s", "t", "c", "qu", "jusqu", "lorsqu", "puisqu", "quoiqu"}

# The word list from the book's compound-splitting example, plus a few A17 words.
GERMAN_COMPOUND_PARTS = {
    "kalt", "start", "heizung", "lager", "dichtung", "ring", "fehler", "sperre",
    "vorwarm", "zyklus", "umgebung", "temperatur", "ruckschlag", "ventil",
    "kuhlmittel", "leitung", "ruck", "wartung", "handbuch", "storung", "bericht",
}


@dataclass
class Token:
    term: str
    position: int
    position_length: int
    start: int
    end: int
    type: str

    def as_dict(self) -> dict:
        return asdict(self)


def fold_diacritics(s: str) -> str:
    s = s.replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def is_identifier(raw: str) -> bool:
    """A17-004, SB-113, MH-4471-B, A17: letters and digits mixed."""
    return any(c.isdigit() for c in raw) and any(c.isalpha() for c in raw)


def _norm_hyphens(s: str) -> str:
    for h in HYPHENS[1:]:
        s = s.replace(h, "-")
    return s


def stem(term: str, lang: str) -> str:
    if lang == "en":
        if len(term) > 4 and term.endswith("ies") and not term.endswith(("eies", "aies")):
            return term[:-3] + "y"
        if len(term) > 3 and term.endswith("s") and not term.endswith(("ss", "us", "is")):
            return term[:-1]
        return term
    if lang == "fr":
        if len(term) > 3 and term[-1] in "sx":
            return term[:-1]
        return term
    return term


def decompound(term: str, words=GERMAN_COMPOUND_PARTS, min_word=5, min_sub=2, max_sub=15):
    """Dictionary decompounder: every substring found in the word list, left to right."""
    if len(term) < min_word:
        return []
    found = []
    for i in range(len(term)):
        for j in range(i + min_sub, min(len(term), i + max_sub) + 1):
            sub = term[i:j]
            if sub in words and sub != term:
                found.append(sub)
    return found


def analyze(text: str, lang: str = "en", *, stopwords: bool = True, stemming: bool = True) -> list[Token]:
    """Analyze ``text`` with the analyzer for ``lang`` ("en", "de" or "fr")."""
    out: list[Token] = []
    pos = -1
    stops = STOPWORDS.get(lang, set()) if stopwords else set()
    for m in _TOKEN_RE.finditer(text):
        raw, start, end = m.group(0), m.start(), m.end()
        # Identifiers and numbers (anything with a digit) stay whole: A17-004, SB-113, 4.5.
        if any(c.isdigit() for c in raw) and not any(a in raw for a in APOSTROPHES):
            pos += 1
            ttype = "<ID>" if any(c.isalpha() for c in raw) or any(h in raw for h in HYPHENS) else "<NUM>"
            out.append(Token(_norm_hyphens(raw).lower(), pos, 1, start, end, ttype))
            continue
        # Ordinary words: split hyphenated and dotted words into pieces with their own offsets.
        pieces = [(p.group(0), start + p.start(), start + p.end())
                  for p in re.finditer(rf"[^{HYPHENS}.]+", raw)]
        for piece, ps, pe in pieces:
            term = piece.lower()
            ttype = "<ALNUM>"
            if any(a in term for a in APOSTROPHES):
                head, _, tail = re.split(f"([{APOSTROPHES}])", term, maxsplit=1)[0:3]
                if lang == "fr" and head in FRENCH_ELISIONS:
                    term = tail
                elif lang == "en" and tail == "s":
                    term = head
                else:
                    term = term.replace("’", "'")
            pos += 1
            if term in stops:
                continue  # gap in positions
            if lang in ("de", "fr"):
                term = fold_diacritics(term)
            if stemming:
                term = stem(term, lang)
            out.append(Token(term, pos, 1, ps, pe, ttype))
            if lang == "de":
                for sub in decompound(term):
                    out.append(Token(sub, pos, 1, ps, pe, "<SUBWORD>"))
    return out


def terms(text: str, lang: str = "en") -> list[str]:
    return [t.term for t in analyze(text, lang)]


def format_tokens(tokens: list[Token], text: str) -> str:
    lines = [f"{'pos':>3} {'len':>3} {'start':>5} {'end':>5}  {'type':<9} {'term':<20} source"]
    for t in tokens:
        lines.append(f"{t.position:>3} {t.position_length:>3} {t.start:>5} {t.end:>5}  "
                     f"{t.type:<9} {t.term:<20} {text[t.start:t.end]!r}")
    return "\n".join(lines)
