"""Load the A17 corpus, queries and judgments."""
from __future__ import annotations

import json
import os
from pathlib import Path


def repo_root() -> Path:
    """The companion repository root (overridable with SDABOOK_ROOT)."""
    env = os.environ.get("SDABOOK_ROOT")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "corpus" / "a17" / "records.ndjson").exists():
            return parent
    return Path.cwd()


def corpus_dir() -> Path:
    return repo_root() / "corpus" / "a17"


def load_records(path: str | Path | None = None) -> list[dict]:
    path = Path(path) if path else corpus_dir() / "records.ndjson"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_queries(path: str | Path | None = None) -> list[dict]:
    path = Path(path) if path else corpus_dir() / "queries.jsonl"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_qrels(path: str | Path | None = None) -> dict[str, dict[str, int]]:
    """TREC qrels: ``query_id 0 doc_id grade`` -> {query_id: {doc_id: grade}}."""
    path = Path(path) if path else corpus_dir() / "qrels.txt"
    out: dict[str, dict[str, int]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            qid, _, doc, grade = line.split()
            out.setdefault(qid, {})[doc] = int(grade)
    return out


def record_text(record: dict, lang: str) -> str:
    """Title and body of one language, joined by a newline."""
    parts = [record.get("title", {}).get(lang), record.get("body", {}).get(lang)]
    return "\n".join(p for p in parts if p)


def languages(record: dict) -> list[str]:
    langs = set(record.get("title", {})) | set(record.get("body", {}))
    return sorted(langs)
