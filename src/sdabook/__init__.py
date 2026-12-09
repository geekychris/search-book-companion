"""Reference engine for "Search, Discovery, and Answers": deliberately small and slow,
so that every intermediate value (tokens, postings, per-term scores) is visible."""
from .analysis import Token, analyze, format_tokens
from .bm25 import BM25, Hit
from .corpus import load_qrels, load_queries, load_records
from .dense import ExactCosine, embed
from .index import PositionalIndex, Posting

__version__ = "0.1.0"
__all__ = ["Token", "analyze", "format_tokens", "BM25", "Hit", "load_records", "load_queries",
           "load_qrels", "ExactCosine", "embed", "PositionalIndex", "Posting"]
