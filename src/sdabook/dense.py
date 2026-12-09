"""An exact cosine scorer: the ground truth that ANN recall is measured against.

The companion ships no embedding model, so vectors come from a deterministic,
model-free embedding (hashed character trigrams of the analyzed terms, L2-normalized).
It has a little of the behaviour the book describes (A17-004 and A17-040 share most
trigrams, so their vectors are close: cosine 0.57) and none of a trained model's
semantics. Swap ``embed`` for a real model to run the dense chapters for real;
``ExactCosine`` does not change.
"""
from __future__ import annotations

import hashlib

import numpy as np

from .analysis import analyze
from .corpus import languages, record_text

DIM = 256


def _bucket(s: str, dim: int) -> tuple[int, float]:
    h = int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "little")
    return h % dim, (1.0 if (h >> 63) & 1 else -1.0)


def embed(text: str, lang: str = "en", dim: int = DIM) -> np.ndarray:
    v = np.zeros(dim, dtype=np.float32)
    for t in analyze(text, lang):
        padded = f"#{t.term}#"
        for i in range(len(padded) - 2):
            j, sign = _bucket(padded[i:i + 3], dim)
            v[j] += sign
    n = np.linalg.norm(v)
    return v / n if n else v


def embed_record(record: dict, dim: int = DIM) -> np.ndarray:
    v = sum((embed(record_text(record, l), l, dim) for l in languages(record)), np.zeros(dim, np.float32))
    n = np.linalg.norm(v)
    return v / n if n else v


class ExactCosine:
    """Brute-force cosine top-k over every vector: O(N * d) per query, exact."""

    def __init__(self, keys: list[str], vectors: np.ndarray):
        self.keys = keys
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        self.vectors = vectors / np.where(norms == 0, 1, norms)

    @classmethod
    def from_records(cls, records: list[dict], dim: int = DIM) -> "ExactCosine":
        return cls([r["revision_id"] for r in records],
                   np.stack([embed_record(r, dim) for r in records]))

    def search(self, query_vec: np.ndarray, k: int = 10) -> list[tuple[str, float]]:
        q = query_vec / (np.linalg.norm(query_vec) or 1.0)
        scores = self.vectors @ q
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], self.keys[i]))[:k]
        return [(self.keys[i], float(scores[i])) for i in order]
