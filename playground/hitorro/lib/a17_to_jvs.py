#!/usr/bin/env python3
"""Convert A17 corpus records (corpus/a17/records.ndjson) into HiTorro JVS documents.

Input: one JSON record per line, shaped
  {source_id, canonical_id, revision_id, type, status, supersedes, valid_from, valid_to,
   assemblies, components, title:{en,de?}, body:{en,de?,fr?}, acl:{groups}, ...}

Output: one JVS document per line, of JVS type `a17_record` (config/types/a17_record.json):
  - id.domain = "a17", id.did = revision_id         -> the KV store key is "a17/<revision_id>", e.g.
    "a17/SB-113@C". Not source_id: that is a location, shared by revisions (SB-113 rev B and rev C)
  - title/body become multi-language strings (MLS):  {"mls": [{"lang": "en", "text": ...}, ...]}
  - the record's own `type` becomes `record_type` (in JVS, `type` names the JVS type)
  - identifiers (canonical_id, revision_id, assemblies, components, ...) stay verbatim,
    and are indexed as untokenized identifier fields
  - demo_document fields used by the playground's Search tab facets are filled in:
    department = record type, classification = status, keywords = assemblies + components

Fields the converter does not know are kept under `extra` so nothing is silently lost
(they are stored, not indexed).

Usage: a17_to_jvs.py [records.ndjson] > a17-jvs.ndjson     (reads stdin when no path or "-")
Standard library only.
"""
import json
import sys

KNOWN = {"source_id", "canonical_id", "revision_id", "type", "status", "supersedes", "valid_from",
         "valid_to", "assemblies", "components", "title", "body", "acl", "supplier", "site",
         "duplicate_of", "conflicts_with", "materials", "clicks_90d"}

# Order in which languages appear in the MLS arrays; others follow alphabetically.
LANG_ORDER = ["en", "de", "fr"]


def as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x) for x in v if x is not None and str(x) != ""]
    return [str(v)]


def mls(value):
    """{en: "...", de: "..."} (or a plain string, taken as English) -> {"mls": [...]}"""
    if value is None:
        return None
    if isinstance(value, str):
        value = {"en": value}
    if not isinstance(value, dict):
        return None
    langs = sorted(value, key=lambda l: (LANG_ORDER.index(l) if l in LANG_ORDER else 99, l))
    elems = [{"lang": l, "text": value[l]} for l in langs if isinstance(value[l], str) and value[l].strip()]
    return {"mls": elems} if elems else None


def convert(rec):
    key = rec.get("revision_id") or rec.get("source_id") or rec.get("canonical_id")
    if not key:
        raise ValueError("record has no revision_id, source_id or canonical_id")
    sid = rec.get("source_id")
    rtype = rec.get("type")
    status = rec.get("status")
    assemblies = as_list(rec.get("assemblies"))
    components = as_list(rec.get("components"))
    acl = rec.get("acl") or {}

    doc = {"type": "a17_record", "id": {"domain": "a17", "did": str(key)}}
    for field in ("title", "body"):
        m = mls(rec.get(field))
        if m:
            doc[field] = m
    langs = sorted({e["lang"] for f in ("title", "body") if f in doc for e in doc[f]["mls"]})

    scalars = {
        "source_id": sid, "canonical_id": rec.get("canonical_id"), "revision_id": rec.get("revision_id"),
        "record_type": rtype, "status": status,
        "valid_from": rec.get("valid_from"), "valid_to": rec.get("valid_to"),
        "supplier": rec.get("supplier"), "site": rec.get("site"),
        # demo_document fields, so the Search tab's default facets show something meaningful
        "department": rtype, "classification": status,
    }
    for k, v in scalars.items():
        if v is not None and v != "":
            doc[k] = str(v)
    lists = {
        "supersedes": as_list(rec.get("supersedes")), "duplicate_of": as_list(rec.get("duplicate_of")),
        "conflicts_with": as_list(rec.get("conflicts_with")), "materials": as_list(rec.get("materials")),
        "assemblies": assemblies, "components": components,
        "acl_groups": as_list(acl.get("groups") if isinstance(acl, dict) else None),
        "languages": langs, "keywords": assemblies + components,
    }
    for k, v in lists.items():
        if v:
            doc[k] = v
    if isinstance(rec.get("clicks_90d"), int):
        doc["clicks_90d"] = rec["clicks_90d"]
    extra = {k: v for k, v in rec.items() if k not in KNOWN}
    if extra:
        doc["extra"] = extra
    return doc


def main(argv):
    path = argv[1] if len(argv) > 1 else "-"
    src = sys.stdin if path == "-" else open(path, encoding="utf-8")
    out = sys.stdout
    n = bad = 0
    with src:
        for lineno, line in enumerate(src, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.write(json.dumps(convert(json.loads(line)), ensure_ascii=False) + "\n")
                n += 1
            except Exception as e:  # keep going; report at the end
                bad += 1
                print(f"a17_to_jvs: line {lineno}: {e}", file=sys.stderr)
    print(f"a17_to_jvs: converted {n} records, skipped {bad}", file=sys.stderr)
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
