"""Chapter 1, Acquire and Maintain the Corpus.
Section: The scope of search begins with acquisition > Acquisition modes > Push and API connectors.
Source: book/chapters/ch01-corpus.adoc, listing at line 99.

Runs the book's timestamp-watermark sync (overlap window, tie-break on ID,
version-checked idempotent upserts) against a small in-memory source built from
A17 corpus records. The scaffolding reproduces the failure the book describes: a
late commit whose timestamp is older than the watermark. A strict ``modified >
watermark`` sync misses it; the overlap window re-reads it, and the duplicates it
re-reads are discarded by ``upsert_if_newer``. Timestamps and versions are illustrative.

Run: .venv/bin/python examples/ch01-corpus/incremental_sync.py
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def incremental_sync(source, store, overlap_seconds=120):
    """Timestamp-watermark sync made safe with an overlap window,
    tie-breaking on ID, and version-checked idempotent upserts."""
    cursor = store.load_cursor()            # (modified_ts, item_id)
    since = cursor.modified_ts - overlap_seconds   # re-read a window
    newest = cursor
    for item in source.changed_since(since, order_by=("modified", "id")):
        key = (item.modified_ts, item.id)
        if item.deleted:
            store.emit_tombstone(item.id, item.version, item.modified_ts)
        else:
            store.upsert_if_newer(item.id, item.version, item)
        newest = max(newest, key)
    store.save_cursor(newest)               # commit only after the batch is durable


# ---------------------------------------------------------------- scaffolding
class Cursor(NamedTuple):
    """A tuple, so max(newest, key) in the listing compares it with (ts, id) directly."""
    modified_ts: int
    item_id: str


@dataclass
class Item:
    id: str
    version: int
    modified_ts: int
    deleted: bool = False


class Source:
    """Items become visible only once committed (late commits keep an old timestamp)."""

    def __init__(self):
        self.items = {}

    def commit(self, item):
        self.items[item.id] = item

    def changed_since(self, since, order_by=("modified", "id")):
        rows = [i for i in self.items.values() if i.modified_ts > since]
        return sorted(rows, key=lambda i: (i.modified_ts, i.id))


class Store:
    def __init__(self):
        self.docs, self.cursor, self.writes, self.skipped = {}, Cursor(0, ""), 0, 0

    def load_cursor(self):
        return self.cursor

    def save_cursor(self, c):
        self.cursor = c if isinstance(c, Cursor) else Cursor(*c)

    def upsert_if_newer(self, id_, version, item):
        if id_ in self.docs and self.docs[id_] >= version:
            self.skipped += 1               # replayed change: harmless
            return
        self.docs[id_] = version
        self.writes += 1

    def emit_tombstone(self, id_, version, ts):
        self.docs.pop(id_, None)
        self.writes += 1


def strict_sync(source, store):
    """The naive design: modified > watermark, no overlap."""
    since = store.cursor.modified_ts
    for item in source.changed_since(since):
        if item.deleted:
            store.emit_tombstone(item.id, item.version, item.modified_ts)
        else:
            store.upsert_if_newer(item.id, item.version, item)
        store.cursor = max(store.cursor, Cursor(item.modified_ts, item.id))


def main():
    ids = [json.loads(l)["revision_id"] for l in open(CORPUS, encoding="utf-8")][:6]
    t0 = 1_000_000
    runs = {}
    for name, sync in (("strict  >  watermark", strict_sync),
                       ("overlap window 120 s", incremental_sync)):
        src, store = Source(), Store()
        for n, i in enumerate(ids[:4]):
            src.commit(Item(i, 1, t0 + 10 * n))
        sync(src, store)                                   # first round
        # A transaction that started at t0+25 commits only now (late commit) ...
        src.commit(Item(ids[4], 1, t0 + 25))
        # ... and a normal later change and a deletion arrive.
        src.commit(Item(ids[5], 1, t0 + 60))
        src.commit(Item(ids[0], 2, t0 + 61, deleted=True))
        sync(src, store)                                   # second round
        runs[name] = store
        missing = [i for i in ids[1:] if i not in store.docs]
        print(f"{name}: indexed={sorted(store.docs)}")
        print(f"   writes={store.writes} replays discarded={store.skipped} "
              f"missing={missing} cursor={tuple(store.cursor)}")
    assert ids[4] not in runs["strict  >  watermark"].docs
    assert ids[4] in runs["overlap window 120 s"].docs
    assert ids[0] not in runs["overlap window 120 s"].docs   # tombstone applied
    print("The overlap window re-reads the late commit; upsert_if_newer discards the re-read duplicates.")


if __name__ == "__main__":
    main()
