"""``sdabook``: inspect the reference engine over corpus/a17.

    sdabook analyze "Kaltstartheizung der Lagerdichtung" --lang de
    sdabook search "A17-004 seal" --explain
    sdabook search "cold soak restart" --dense
    sdabook dump-postings a17-004
"""
from __future__ import annotations

import argparse
import sys

from .analysis import analyze, format_tokens
from .bm25 import BM25, DEFAULT_GROUPS
from .corpus import load_records
from .index import PositionalIndex


def _engine(args):
    records = load_records(args.corpus)
    return records, PositionalIndex.from_records(records)


def cmd_analyze(args) -> int:
    text = " ".join(args.text) if args.text else sys.stdin.read()
    print(f"analyzer: {args.lang}   text: {text!r}")
    print(format_tokens(analyze(text, args.lang), text))
    return 0


def cmd_search(args) -> int:
    records, index = _engine(args)
    groups = None if args.all_groups else (args.groups.split(",") if args.groups else DEFAULT_GROUPS)
    if args.dense:
        from .bm25 import visible
        from .dense import ExactCosine, embed

        allowed = [r for r in records if visible(r, groups, args.as_of, args.current)]
        scorer = ExactCosine.from_records(allowed)
        print(f"exact cosine over {len(allowed)} visible records (hashed-trigram embedding)")
        for rank, (key, score) in enumerate(scorer.search(embed(args.query), args.k), 1):
            print(f"{rank:>2}. {score:.4f}  {key}")
        return 0
    bm25 = BM25(index, k1=args.k1, b=args.b)
    hits = bm25.search(args.query, args.k, groups=groups, as_of=args.as_of, current_only=args.current)
    by_key = {r["revision_id"]: r for r in records}
    print(f"query: {args.query!r}   groups: {','.join(groups) if groups else '(all)'}"
          f"{'   current only' if args.current else ''}")
    if not hits:
        print("no hits")
    for rank, h in enumerate(hits, 1):
        r = by_key[h.key]
        title = next(iter(r["title"].values()))
        print(f"{rank:>2}. {h.score:7.4f}  {h.key:<26} [{r['type']}, {r['status']}]  {title}")
        if args.explain:
            print("     " + bm25.explain(h).replace("\n", "\n     "))
    return 0


def cmd_dump(args) -> int:
    _, index = _engine(args)
    print(index.dump_postings(args.term, args.field))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sdabook", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--corpus", help="path to records.ndjson (default: corpus/a17)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="print tokens, positions and offsets")
    a.add_argument("text", nargs="*")
    a.add_argument("--lang", default="en", choices=["en", "de", "fr"])
    a.set_defaults(func=cmd_analyze)

    s = sub.add_parser("search", help="BM25 search with optional per-term explanation")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=10)
    s.add_argument("--explain", action="store_true")
    s.add_argument("--dense", action="store_true", help="exact cosine instead of BM25")
    s.add_argument("--groups", help=f"comma-separated ACL groups (default {','.join(DEFAULT_GROUPS)})")
    s.add_argument("--all-groups", action="store_true", help="no ACL filter")
    s.add_argument("--current", action="store_true", help="exclude superseded/withdrawn/quarantined")
    s.add_argument("--as-of", help="date for validity checks (default today)")
    s.add_argument("--k1", type=float, default=1.2)
    s.add_argument("--b", type=float, default=0.75)
    s.set_defaults(func=cmd_search)

    d = sub.add_parser("dump-postings", help="print the postings of TERM")
    d.add_argument("term")
    d.add_argument("--field", help="text_en, text_de, text_fr or ids (default all)")
    d.set_defaults(func=cmd_dump)

    args = p.parse_args(argv)
    if getattr(args, "corpus", None) is None:
        args.corpus = None
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
